import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.db import get_connection, init_db
from app.schemas import InterviewSlot, SlotBookRequest


STANDARD_TIME_WINDOWS = ["09:30 AM", "11:00 AM", "02:00 PM", "04:00 PM", "05:30 PM"]
EARLY_JOIN_MINUTES = 10
WINDOW_DURATION_MINUTES = 60


def _parse_slot_hour(time_label: str) -> int:
    dt = datetime.strptime(time_label, "%I:%M %p")
    return dt.hour * 60 + dt.minute


def _slot_local_datetime(slot_date_str: str, slot_time_str: str, tz) -> datetime:
    d = date.fromisoformat(slot_date_str)
    t = datetime.strptime(slot_time_str, "%I:%M %p").time()
    return datetime.combine(d, t, tzinfo=tz)


def _format_time_left(total_seconds: int) -> str:
    if total_seconds <= 0:
        return "Open now"
    total_mins = max(1, total_seconds // 60)
    hours, mins = divmod(total_mins, 60)
    if hours >= 24:
        days, rem_hours = divmod(hours, 24)
        if rem_hours > 0:
            return f"{hours} hrs {mins} mins left ({days}d {rem_hours}h)"
        return f"{hours} hrs {mins} mins left"
    if hours > 0:
        return f"{hours} hr{'s' if hours != 1 else ''} {mins} min{'s' if mins != 1 else ''} left"
    return f"{mins} min{'s' if mins != 1 else ''} left"


def _compute_slot_timing(slot_date_str: str, slot_time_str: str) -> tuple[bool, str, str]:
    """Return (can_launch, time_left_label, detail_message) relative to current real-world local time."""
    now_local = datetime.now().astimezone()
    slot_dt = _slot_local_datetime(slot_date_str, slot_time_str, now_local.tzinfo)
    open_dt = slot_dt - timedelta(minutes=EARLY_JOIN_MINUTES)
    close_dt = slot_dt + timedelta(minutes=WINDOW_DURATION_MINUTES)

    if now_local < open_dt:
        diff_sec = int((slot_dt - now_local).total_seconds())
        label = _format_time_left(diff_sec)
        msg = (
            f"Scheduled interview is not open yet: {label} until your slot on "
            f"{slot_date_str} at {slot_time_str} (opens {EARLY_JOIN_MINUTES} mins prior)."
        )
        return False, label, msg

    if now_local > close_dt:
        return (
            False,
            "Slot expired",
            f"The interview window for {slot_date_str} at {slot_time_str} has passed. Please book a new slot.",
        )

    return True, "Ready to join now", "Slot is open now."


def get_available_slots(target_date: Optional[str] = None) -> dict:
    init_db()
    now_local = datetime.now().astimezone()
    today_date = now_local.date()

    if target_date:
        try:
            chosen = date.fromisoformat(target_date)
        except ValueError as exc:
            raise ValueError("Invalid date format; expected YYYY-MM-DD.") from exc
    else:
        chosen = today_date

    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT slot_time FROM interview_slots WHERE slot_date = ? AND status = 'BOOKED'",
            (chosen.isoformat(),),
        ).fetchall()
        booked_times = {r["slot_time"] for r in rows}
    finally:
        conn.close()

    now_minutes = now_local.hour * 60 + now_local.minute
    slots = []
    for label in STANDARD_TIME_WINDOWS:
        slot_mins = _parse_slot_hour(label)
        is_past = chosen < today_date or (chosen == today_date and slot_mins <= now_minutes + 15)
        slots.append(
            {
                "time": label,
                "available": (not is_past) and (label not in booked_times),
                "reason": "Past time" if is_past else ("Already booked" if label in booked_times else "Available"),
            }
        )

    upcoming_dates = [(today_date + timedelta(days=i)).isoformat() for i in range(0, 21)]
    return {"date": chosen.isoformat(), "upcoming_dates": upcoming_dates, "slots": slots}


def book_interview_slot(associate_id: str, req: SlotBookRequest) -> InterviewSlot:
    init_db()
    now_local = datetime.now().astimezone()
    today_date = now_local.date()
    try:
        chosen = date.fromisoformat(req.slot_date)
    except ValueError as exc:
        raise ValueError("Invalid slot date; expected YYYY-MM-DD.") from exc

    if chosen < today_date:
        raise ValueError("Cannot book an interview slot in the past.")
    if chosen == today_date:
        try:
            slot_mins = _parse_slot_hour(req.slot_time)
            if slot_mins <= now_local.hour * 60 + now_local.minute:
                raise ValueError("That time slot has already passed today. Please pick a later time or future date.")
        except ValueError as exc:
            if "already passed" in str(exc):
                raise

    conn = get_connection()
    try:
        conflict = conn.execute(
            "SELECT 1 FROM interview_slots WHERE slot_date = ? AND slot_time = ? AND status = 'BOOKED'",
            (req.slot_date, req.slot_time),
        ).fetchone()
        if conflict:
            raise ValueError(f"The {req.slot_time} slot on {req.slot_date} is already booked. Choose another time.")

        can_launch, time_left_label, _ = _compute_slot_timing(req.slot_date, req.slot_time)
        slot = InterviewSlot(
            slot_id=f"slot-{uuid.uuid4().hex[:6]}",
            associate_id=associate_id,
            account_id=req.account_id,
            slot_date=req.slot_date,
            slot_time=req.slot_time,
            panel_type=req.panel_type,
            status="BOOKED",
            can_launch=can_launch,
            time_left_label=time_left_label,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        conn.execute(
            """
            INSERT INTO interview_slots (slot_id, associate_id, account_id, slot_date, slot_time, panel_type, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                slot.slot_id,
                slot.associate_id,
                slot.account_id,
                slot.slot_date,
                slot.slot_time,
                slot.panel_type,
                slot.status,
                slot.created_at,
            ),
        )
        conn.commit()
        return slot
    finally:
        conn.close()


def list_user_slots(associate_id: str) -> list[InterviewSlot]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM interview_slots WHERE associate_id = ? AND status != 'CANCELLED' ORDER BY slot_date ASC, slot_time ASC",
            (associate_id,),
        ).fetchall()
        result: list[InterviewSlot] = []
        for r in rows:
            can_launch, time_left_label, _ = _compute_slot_timing(r["slot_date"], r["slot_time"])
            result.append(
                InterviewSlot(
                    slot_id=r["slot_id"],
                    associate_id=r["associate_id"],
                    account_id=r["account_id"],
                    slot_date=r["slot_date"],
                    slot_time=r["slot_time"],
                    panel_type=r["panel_type"],
                    status=r["status"],
                    can_launch=can_launch,
                    time_left_label=time_left_label,
                    created_at=r["created_at"],
                )
            )
        return result
    finally:
        conn.close()


def check_slot_launch_eligibility(associate_id: str, slot_id: str) -> dict:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM interview_slots WHERE slot_id = ? AND associate_id = ? AND status = 'BOOKED'",
            (slot_id, associate_id),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        raise ValueError("Booked interview slot not found.")

    can_launch, time_left_label, message = _compute_slot_timing(row["slot_date"], row["slot_time"])
    return {
        "slot_id": row["slot_id"],
        "can_launch": can_launch,
        "time_left_label": time_left_label,
        "message": message,
        "slot_date": row["slot_date"],
        "slot_time": row["slot_time"],
    }


def cancel_interview_slot(associate_id: str, slot_id: str) -> bool:
    init_db()
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE interview_slots SET status = 'CANCELLED' WHERE slot_id = ? AND associate_id = ?",
            (slot_id, associate_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()
