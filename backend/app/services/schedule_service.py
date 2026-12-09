import json
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.db import get_connection, init_db
from app.schemas import (
    CourseModule,
    ScheduleGenerateRequest,
    StudyDayItem,
    StudyScheduleResponse,
)
from app.store import store


def _level_label(score: int) -> str:
    if score == 0:
        return "Introduction"
    if score < 50:
        return "Beginner"
    if score < 75:
        return "Intermediate"
    return "Advanced"


def _build_course_for_day(skill: str, level_tier: str, daily_minutes: int, is_final: bool, is_rehearsal: bool) -> tuple[str, list[CourseModule]]:
    if is_final:
        return (
            f"Internal Hiring Interview Day — Final Readiness Check ({skill})",
            [
                CourseModule(title="15-Min Key Formula & Flashcard Warmup", duration_minutes=15, objective="Refresh high-weight edge cases & architecture trade-offs."),
                CourseModule(title="Final Proctored Technical Assessment", duration_minutes=max(20, daily_minutes - 15), objective="Verify >= 85% readiness before joining live panel."),
            ],
        )
    if is_rehearsal:
        return (
            f"Full Dress Rehearsal & Cross-Skill Architecture ({skill})",
            [
                CourseModule(title="End-to-End Integration Walkthrough", duration_minutes=max(15, daily_minutes // 3), objective="Connect auth, concurrency, data validation, and API contracts."),
                CourseModule(title="Timed Proctored Mock Interview", duration_minutes=max(25, (daily_minutes * 2) // 3), objective="Simulate real internal panel pressure with live code checks."),
            ],
        )

    read_mins = max(15, int(daily_minutes * 0.45))
    lab_mins = max(15, int(daily_minutes * 0.30))
    quiz_mins = max(10, daily_minutes - read_mins - lab_mins)

    if level_tier == "Introduction":
        title = f"{skill}: Zero-to-One Foundations & Mental Model"
        modules = [
            CourseModule(title=f"Module 1: Introduction to {skill} from Scratch", duration_minutes=read_mins, objective="Learn core concepts, syntax, and why teams use it."),
            CourseModule(title=f"Module 2: Guided Starter Lab ({skill})", duration_minutes=lab_mins, objective="Practice writing clean, type-safe starter functions."),
            CourseModule(title="Module 3: End-of-Day Proctored Mock Check", duration_minutes=quiz_mins, objective="Verify today's reading with a short proctored assessment."),
        ]
    elif level_tier == "Beginner":
        title = f"{skill}: Core Patterns & Safe Input Handling"
        modules = [
            CourseModule(title=f"Module 1: Core {skill} Workflows & Guardrails", duration_minutes=read_mins, objective="Master common bugs, error handling, and boundary checks."),
            CourseModule(title=f"Module 2: Flashcards & Hands-On Coding Task", duration_minutes=lab_mins, objective="Implement defensive logic cleanly."),
            CourseModule(title="Module 3: End-of-Day Proctored Mock Check", duration_minutes=quiz_mins, objective="Score >= 85% to advance your skill mastery."),
        ]
    elif level_tier == "Intermediate":
        title = f"{skill}: Production Patterns & Failure Isolation"
        modules = [
            CourseModule(title=f"Module 1: Production {skill} Architecture & Pitfalls", duration_minutes=read_mins, objective="Handle retries, concurrency, and partial failures safely."),
            CourseModule(title=f"Module 2: Deep-Dive Flashcards & Coding Lab", duration_minutes=lab_mins, objective="Build resilient production-grade functions."),
            CourseModule(title="Module 3: End-of-Day Proctored Mock Check", duration_minutes=quiz_mins, objective="Defend your solution against the Strict AI Reviewer."),
        ]
    else:
        title = f"{skill}: Advanced Internals, Scale & Hardening"
        modules = [
            CourseModule(title=f"Module 1: Advanced {skill} Optimization & Edge Cases", duration_minutes=read_mins, objective="Analyze latency, memory bounds, security & race conditions."),
            CourseModule(title=f"Module 2: System-Level Hardening Kata", duration_minutes=lab_mins, objective="Solve high-bar architectural coding problems."),
            CourseModule(title="Module 3: End-of-Day Proctored Mock Check", duration_minutes=quiz_mins, objective="Maintain >= 85% clearance readiness."),
        ]
    return title, modules


def generate_study_schedule(associate_id: str, req: ScheduleGenerateRequest) -> StudyScheduleResponse:
    init_db()
    associate = store.get_associate(associate_id)
    account = store.get_account(req.account_id)
    if not associate or not account:
        raise ValueError("Profile or Target Job Description not found. Complete Step 1 first.")

    local_now = datetime.now().astimezone()
    start_dt = local_now.date()
    total_days = req.days

    if req.target_interview_date:
        try:
            parsed_target = date.fromisoformat(req.target_interview_date)
            if parsed_target >= start_dt:
                diff = (parsed_target - start_dt).days + 1
                total_days = max(1, min(90, diff))
        except ValueError:
            pass

    target_dt = start_dt + timedelta(days=total_days - 1)

    # Order skills by highest gap priority first
    ordered_skills: list[tuple[str, int]] = []
    if associate.gaps:
        for g in associate.gaps:
            ordered_skills.append((g.skill, g.current_level))
    else:
        for item in account.skill_rubric:
            lvl = associate.current_skills.get(item.skill, 0)
            ordered_skills.append((item.skill, lvl))

    if not ordered_skills:
        ordered_skills = [("Software Engineering", 0)]

    # Weighted expansion across study days (days 1 .. total_days - 2)
    study_slots = max(1, total_days - 2)
    weighted_pool: list[tuple[str, int]] = []
    for sk, lvl in ordered_skills:
        repeats = 3 if lvl < 50 else 2 if lvl < 75 else 1
        for _ in range(repeats):
            weighted_pool.append((sk, lvl))

    plan: list[StudyDayItem] = []
    for idx in range(total_days):
        day_num = idx + 1
        cal_date = start_dt + timedelta(days=idx)
        is_rehearsal = day_num == total_days - 1 and total_days >= 4
        is_final = day_num == total_days

        skill_name, cur_lvl = weighted_pool[idx % len(weighted_pool)]
        tier = _level_label(cur_lvl)
        course_title, modules = _build_course_for_day(
            skill_name, tier, req.daily_minutes, is_final=is_final, is_rehearsal=is_rehearsal
        )

        status = "today" if idx == 0 else "upcoming"
        plan.append(
            StudyDayItem(
                day_number=day_num,
                date=cal_date.isoformat(),
                weekday=cal_date.strftime("%a"),
                skill_topic=skill_name,
                level_tier=tier,
                course_title=course_title,
                modules=modules,
                daily_minutes=req.daily_minutes,
                reading_completed=False,
                assessment_completed=False,
                assessment_score=None,
                status=status,
            )
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO study_schedules (associate_id, account_id, target_date, daily_minutes, plan_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(associate_id) DO UPDATE SET
                account_id = excluded.account_id,
                target_date = excluded.target_date,
                daily_minutes = excluded.daily_minutes,
                plan_json = excluded.plan_json,
                updated_at = excluded.updated_at
            """,
            (
                associate_id,
                account.account_id,
                target_dt.isoformat(),
                req.daily_minutes,
                json.dumps([d.model_dump() for d in plan]),
                now_iso,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return _hydrate_schedule(
        associate_id=associate_id,
        account_id=account.account_id,
        account_name=account.account_name,
        target_date_str=target_dt.isoformat(),
        daily_minutes=req.daily_minutes,
        plan=plan,
        updated_at=now_iso,
    )


def _hydrate_schedule(
    associate_id: str,
    account_id: str,
    account_name: str,
    target_date_str: str,
    daily_minutes: int,
    plan: list[StudyDayItem],
    updated_at: str,
) -> StudyScheduleResponse:
    today_iso = datetime.now().astimezone().date().isoformat()
    today_date = date.fromisoformat(today_iso)
    target_dt = date.fromisoformat(target_date_str)
    days_remaining = max(0, (target_dt - today_date).days)

    today_day_num = 1
    completed = 0
    for day in plan:
        if day.reading_completed or day.assessment_completed:
            completed += 1
        if day.date == today_iso:
            today_day_num = day.day_number
            day.status = "completed" if (day.reading_completed and day.assessment_completed) else "today"
        elif day.date < today_iso:
            day.status = "completed" if (day.reading_completed or day.assessment_completed) else "today"
        else:
            day.status = "completed" if (day.reading_completed and day.assessment_completed) else "upcoming"

    return StudyScheduleResponse(
        associate_id=associate_id,
        account_id=account_id,
        account_name=account_name,
        start_date=plan[0].date if plan else today_iso,
        target_interview_date=target_date_str,
        days_remaining=days_remaining,
        daily_minutes=daily_minutes,
        completed_days=completed,
        total_days=len(plan),
        today_day_number=today_day_num,
        plan=plan,
        updated_at=updated_at,
    )


def get_study_schedule(associate_id: str) -> Optional[StudyScheduleResponse]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM study_schedules WHERE associate_id = ?", (associate_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        return None

    acc = store.get_account(row["account_id"])
    acc_name = acc.account_name if acc else "Target Role"
    plan = [StudyDayItem(**d) for d in json.loads(row["plan_json"])]
    return _hydrate_schedule(
        associate_id=associate_id,
        account_id=row["account_id"],
        account_name=acc_name,
        target_date_str=row["target_date"],
        daily_minutes=row["daily_minutes"],
        plan=plan,
        updated_at=row["updated_at"],
    )


def update_schedule_day_progress(
    associate_id: str,
    day_number: int,
    reading_completed: Optional[bool] = None,
    assessment_score: Optional[float] = None,
) -> Optional[StudyScheduleResponse]:
    sched = get_study_schedule(associate_id)
    if not sched:
        return None
    for day in sched.plan:
        if day.day_number == day_number:
            if reading_completed is not None:
                day.reading_completed = reading_completed
            if assessment_score is not None:
                day.assessment_completed = True
                day.assessment_score = assessment_score
                day.reading_completed = True
            break

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE study_schedules SET plan_json = ?, updated_at = ? WHERE associate_id = ?",
            (json.dumps([d.model_dump() for d in sched.plan]), now_iso, associate_id),
        )
        conn.commit()
    finally:
        conn.close()
    return get_study_schedule(associate_id)
