import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.db import get_connection, init_db
from app.schemas import (
    AssociateProfileRequest,
    ManagerAddEmployeeRequest,
    SkillVerificationItem,
    VerifySkillRequest,
)
from app.seed_data import ensure_user_profile
from app.services.auth_service import (
    MANAGER_ROLES,
    RegisterRequest,
    UserPublic,
    assign_employee_manager,
    get_user_by_associate_id,
    get_user_by_id,
    list_associate_users,
    list_employees_for_manager,
    register_user,
)
from app.services.bkt import build_readiness_dashboard
from app.services.notification_service import create_notification
from app.services.twin_service import profile_associate_delta
from app.store import store


def _row_to_verification(row) -> SkillVerificationItem:
    return SkillVerificationItem(
        verification_id=row["verification_id"],
        associate_id=row["associate_id"],
        manager_id=row["manager_id"],
        manager_name=row["manager_name"],
        skill_name=row["skill_name"],
        verified_level=int(row["verified_level"]),
        status=row["status"],
        notes=row["notes"] or "",
        verified_at=row["verified_at"],
    )


def list_skill_verifications(associate_id: str) -> list[SkillVerificationItem]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM skill_verifications WHERE associate_id = ? ORDER BY verified_at DESC",
            (associate_id,),
        ).fetchall()
        return [_row_to_verification(r) for r in rows]
    finally:
        conn.close()


def assert_manager_owns_employee(manager: UserPublic, associate_id: str) -> UserPublic:
    emp = get_user_by_associate_id(associate_id)
    if not emp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee profile '{associate_id}' not found.",
        )
    if manager.role == "admin":
        return emp
    if emp.manager_id != manager.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you can only manage employees assigned directly under you.",
        )
    return emp


def verify_employee_skill(
    manager: UserPublic,
    associate_id: str,
    req: VerifySkillRequest,
) -> SkillVerificationItem:
    if manager.role not in MANAGER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required")

    emp = assert_manager_owns_employee(manager, associate_id)
    prof = ensure_user_profile(emp)
    skill_name = req.skill_name.strip()
    if not skill_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Skill name is required")

    # Match case-insensitively with existing associate skills if present
    matched_key = next(
        (k for k in prof.current_skills.keys() if k.lower() == skill_name.lower()),
        skill_name,
    )
    current_val = int(prof.current_skills.get(matched_key, 0))
    level = int(req.verified_level) if req.verified_level is not None else current_val
    level = max(0, min(100, level))

    now = datetime.now(timezone.utc).isoformat()
    ver_status = "Verified" if req.approved else "Rejected"
    ver_id = f"ver-{uuid.uuid4().hex[:8]}"

    init_db()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO skill_verifications (
                verification_id, associate_id, manager_id, manager_name,
                skill_name, verified_level, status, notes, verified_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(associate_id, skill_name) DO UPDATE SET
                verification_id = excluded.verification_id,
                manager_id = excluded.manager_id,
                manager_name = excluded.manager_name,
                verified_level = excluded.verified_level,
                status = excluded.status,
                notes = excluded.notes,
                verified_at = excluded.verified_at
            """,
            (
                ver_id,
                associate_id,
                manager.user_id,
                manager.name,
                matched_key,
                level,
                ver_status,
                req.notes.strip(),
                now,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # Sync level to associate profile and BKT state when approved
    if req.approved:
        updated_skills = dict(prof.current_skills)
        updated_skills[matched_key] = level
        profile_associate_delta(
            AssociateProfileRequest(
                associate_id=prof.associate_id,
                name=prof.name,
                role=prof.role,
                experience_years=prof.experience_years,
                account_id=prof.account_id,
                current_skills=updated_skills,
                resume_summary=prof.resume_summary,
                git_commit_summary=prof.git_commit_summary,
            )
        )
        skill_state = store.bkt_skill_state.setdefault(associate_id, {})
        skill_state[matched_key] = max(skill_state.get(matched_key, 0.0), round(max(0.25, level / 100.0), 4))

    create_notification(
        user_id=emp.user_id,
        category="verification",
        title=f"Skill {ver_status} by {manager.name}: {matched_key}",
        message=(
            f"Manager {manager.name} marked '{matched_key}' ({level}%) as {ver_status}."
            + (f" Note: {req.notes.strip()}" if req.notes.strip() else "")
        ),
        action_tab="profile",
        action_skill=matched_key,
    )

    return SkillVerificationItem(
        verification_id=ver_id,
        associate_id=associate_id,
        manager_id=manager.user_id,
        manager_name=manager.name,
        skill_name=matched_key,
        verified_level=level,
        status=ver_status,
        notes=req.notes.strip(),
        verified_at=now,
    )


def add_employee_under_manager(manager: UserPublic, req: ManagerAddEmployeeRequest) -> UserPublic:
    if manager.role not in MANAGER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required")

    auth = register_user(
        RegisterRequest(
            name=req.name,
            email=req.email,
            password=req.password,
            role="associate",
            manager_id=manager.user_id,
        )
    )
    emp = auth.user
    cleaned_skills = {
        k.strip(): max(0, min(100, int(v)))
        for k, v in (req.skills or {}).items()
        if k.strip()
    }
    profile_associate_delta(
        AssociateProfileRequest(
            associate_id=emp.linked_associate_id or f"prof-{emp.user_id}",
            name=emp.name,
            role=req.job_role.strip() or "Software Engineer",
            experience_years=req.experience_years,
            account_id="",
            current_skills=cleaned_skills,
            resume_summary=f"Registered under Manager {manager.name}.",
            git_commit_summary=[],
        )
    )
    create_notification(
        user_id=emp.user_id,
        category="today_plan",
        title=f"Welcome to {manager.name}'s Team",
        message="Your profile has been set up under your Manager. Upload a target JD & Resume in Step 1 to begin.",
        action_tab="gaps",
    )
    return emp


def list_assignable_associates(manager: UserPublic) -> list[dict]:
    """Return existing associate accounts not currently assigned to this manager."""
    if manager.role not in MANAGER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required")

    all_associates = list_associate_users()
    available: list[dict] = []
    for emp in all_associates:
        if emp.manager_id == manager.user_id:
            continue
        prof = ensure_user_profile(emp, account_id="")
        curr_mgr = get_user_by_id(emp.manager_id) if emp.manager_id else None
        available.append(
            {
                "user_id": emp.user_id,
                "associate_id": prof.associate_id,
                "name": emp.name,
                "email": emp.email,
                "username": emp.username,
                "job_role": prof.role,
                "skills": prof.current_skills,
                "current_manager_id": emp.manager_id,
                "current_manager_name": curr_mgr.name if curr_mgr else None,
            }
        )
    return available


def assign_existing_employee_to_manager(manager: UserPublic, user_id: str) -> UserPublic:
    if manager.role not in MANAGER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required")

    updated = assign_employee_manager(user_id=user_id, manager_id=manager.user_id)
    ensure_user_profile(updated, account_id="")
    create_notification(
        user_id=updated.user_id,
        category="today_plan",
        title=f"Assigned to Manager {manager.name}",
        message=f"Manager {manager.name} ({manager.email}) added you to their team.",
        action_tab="profile",
    )
    return updated


def get_manager_employees_summary(manager: UserPublic) -> list[dict]:
    if manager.role not in MANAGER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required")

    employees = list_employees_for_manager(manager.user_id)
    results: list[dict] = []
    for emp in employees:
        prof = ensure_user_profile(emp, account_id="")
        dash = build_readiness_dashboard(prof.associate_id)
        verifications = list_skill_verifications(prof.associate_id)
        verified_count = sum(1 for v in verifications if v.status == "Verified")
        results.append(
            {
                "user_id": emp.user_id,
                "associate_id": prof.associate_id,
                "name": prof.name,
                "email": emp.email,
                "job_role": prof.role,
                "experience_years": prof.experience_years,
                "skills": prof.current_skills,
                "account_id": dash.account_id,
                "account_name": dash.account_name,
                "acps_score": dash.acps_score,
                "readiness_status": dash.readiness_status,
                "deployment_approved": dash.deployment_approved,
                "verified_count": verified_count,
                "total_skills": len(prof.current_skills),
                "last_updated_at": prof.updated_at,
            }
        )
    return results
