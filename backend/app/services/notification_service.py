import uuid
from datetime import datetime, timezone

from app.db import get_connection, init_db
from app.schemas import NotificationItem
from app.services.bkt import compute_acps
from app.services.schedule_service import get_study_schedule
from app.services.slot_service import list_user_slots
from app.store import store


def create_notification(
    user_id: str,
    category: str,
    title: str,
    message: str,
    action_tab: str = "",
    action_skill: str = "",
) -> NotificationItem:
    init_db()
    item = NotificationItem(
        notif_id=f"ntf-{uuid.uuid4().hex[:6]}",
        category=category,
        title=title,
        message=message,
        action_tab=action_tab,
        action_skill=action_skill,
        is_read=False,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO notifications (notif_id, user_id, category, title, message, action_tab, action_skill, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                item.notif_id,
                user_id,
                item.category,
                item.title,
                item.message,
                item.action_tab,
                item.action_skill,
                item.created_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return item


def get_user_notifications(user_id: str, associate_id: str) -> list[NotificationItem]:
    """Return dynamic context-aware alerts (Today's Study Plan, Final Assessment, Slots) + persisted score alerts."""
    init_db()
    live_alerts: list[NotificationItem] = []

    associate = store.get_associate(associate_id)
    sched = get_study_schedule(associate_id)
    slots = list_user_slots(associate_id)

    # 1. Dynamic Today's Learning Plan Notification
    if sched:
        today_item = next((d for d in sched.plan if d.day_number == sched.today_day_number), sched.plan[0])
        if not today_item.assessment_completed:
            live_alerts.append(
                NotificationItem(
                    notif_id=f"live-today-{today_item.day_number}",
                    category="today_plan",
                    title=f"Today's Study Goal (Day {today_item.day_number} · {today_item.date})",
                    message=(
                        f"Study {today_item.skill_topic} ({today_item.level_tier} level, {today_item.daily_minutes} min) "
                        f"and complete today's proctored mock assessment."
                    ),
                    action_tab="elai",
                    action_skill=today_item.skill_topic,
                    is_read=False,
                )
            )
        # 2. Final Assessment Countdown Notification
        live_alerts.append(
            NotificationItem(
                notif_id="live-final-countdown",
                category="assessment",
                title=f"Internal Hiring Countdown: {sched.days_remaining} day(s) left",
                message=(
                    f"Target Interview Date: {sched.target_interview_date}. "
                    f"Completed {sched.completed_days}/{sched.total_days} study days."
                ),
                action_tab="schedule",
                action_skill="",
                is_read=False,
            )
        )
    elif associate and associate.gaps:
        top_gap = associate.gaps[0]
        live_alerts.append(
            NotificationItem(
                notif_id="live-start-plan",
                category="today_plan",
                title=f"Recommended Today: Study {top_gap.skill}",
                message=(
                    f"Your current level on {top_gap.skill} is {top_gap.current_level}% (target {top_gap.required_level}%). "
                    f"Generate a 20-day schedule or open the Study Guide."
                ),
                action_tab="schedule",
                action_skill=top_gap.skill,
                is_read=False,
            )
        )

    # 3. Booked Interview Slot Notification
    if slots:
        nxt = slots[0]
        live_alerts.append(
            NotificationItem(
                notif_id=f"live-slot-{nxt.slot_id}",
                category="slot",
                title=f"Booked Internal Interview: {nxt.slot_date} at {nxt.slot_time}",
                message=f"Panel: {nxt.panel_type}. Proctoring will be active during your interview.",
                action_tab="schedule",
                action_skill="",
                is_read=False,
            )
        )

    # 4. Readiness Score Summary Notification
    if associate and associate.account_id and (associate.current_skills or store.get_evaluations(associate_id)):
        acps = compute_acps(associate_id, associate.account_id)
        live_alerts.append(
            NotificationItem(
                notif_id="live-acps-status",
                category="score",
                title=f"Current Readiness Score (ACPS): {acps}%",
                message=(
                    "You meet the 85% clearance threshold!"
                    if acps >= 85.0
                    else f"You need {round(85.0 - acps, 1)}% more to reach the 85% internal hiring clearance bar."
                ),
                action_tab="dashboard",
                action_skill="",
                is_read=False,
            )
        )

    # Persisted event notifications (assessments passed/failed, slot bookings)
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 12",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()

    persisted = [
        NotificationItem(
            notif_id=r["notif_id"],
            category=r["category"],
            title=r["title"],
            message=r["message"],
            action_tab=r["action_tab"],
            action_skill=r["action_skill"],
            is_read=bool(r["is_read"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]

    return live_alerts + persisted


def mark_notification_read(user_id: str, notif_id: str) -> None:
    init_db()
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE notif_id = ? AND user_id = ?",
            (notif_id, user_id),
        )
        conn.commit()
    finally:
        conn.close()


def mark_all_notifications_read(user_id: str) -> None:
    init_db()
    conn = get_connection()
    try:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
        conn.commit()
    finally:
        conn.close()
