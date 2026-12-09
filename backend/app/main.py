import json
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.schemas import (
    AccountIngestRequest,
    AccountTwin,
    AssociateDeltaProfile,
    AssociateProfileRequest,
    DeployDecisionRequest,
    ElaiCapsule,
    ElaiPrepRequest,
    InterviewEvaluateRequest,
    InterviewEvaluationResponse,
    InterviewSlot,
    ManagerAddEmployeeRequest,
    ManagerAssignEmployeeRequest,
    MCQGenerateRequest,
    MCQQuizResponse,
    MCQSubmitRequest,
    MCQSubmitResponse,
    NotificationItem,
    ProctorFrameRequest,
    ProctorFrameResponse,
    ProctoringReport,
    ReadinessDashboardResponse,
    SandboxResult,
    SandboxRunRequest,
    ScheduleGenerateRequest,
    SkillVerificationItem,
    SlotBookRequest,
    StudyScheduleResponse,
    UserProfileResponse,
    UserProfileUpdateRequest,
    VerifySkillRequest,
)
from app.seed_data import ensure_user_profile, seed_demo_data
from app.services.auth_service import (
    MANAGER_ROLES,
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UserPublic,
    authenticate_user,
    get_current_user,
    get_user_by_associate_id,
    get_user_by_id,
    has_registered_users,
    list_all_users,
    list_employees_for_manager,
    list_managers,
    register_user,
    require_roles,
    seed_demo_users,
    update_user_profile_link,
)
from app.services.bkt import (
    build_readiness_dashboard,
    compute_acps,
    update_bkt_after_evaluation,
)
from app.services.doc_parser import (
    extract_text_from_upload,
    parse_jd_document,
    parse_resume_document,
    validate_document_with_llm,
)
from app.services.elai_service import generate_elai_capsule
from app.services.mad_hac import run_mad_hac_debate
from app.services.manager_service import (
    add_employee_under_manager,
    assert_manager_owns_employee,
    assign_existing_employee_to_manager,
    get_manager_employees_summary,
    list_assignable_associates,
    list_skill_verifications,
    verify_employee_skill,
)
from app.services.mcq_service import generate_mcq_quiz, submit_mcq_quiz
from app.services.notification_service import (
    create_notification,
    get_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from app.services.pdf_report import generate_readiness_pdf
from app.services.proctor_service import analyze_proctor_frame
from app.services.sandbox import run_code_sandbox
from app.services.schedule_service import (
    generate_study_schedule,
    get_study_schedule,
    update_schedule_day_progress,
)
from app.services.slot_service import (
    book_interview_slot,
    cancel_interview_slot,
    check_slot_launch_eligibility,
    get_available_slots,
    list_user_slots,
)
from app.services.twin_service import ingest_account_twin, profile_associate_delta
from app.store import store


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_demo_users()
    seed_demo_data()
    yield


app = FastAPI(
    title="DeploySense AI API",
    description="Account-Readiness, 20-Day Internal Hiring Prep, Proctored Interviews & PDF Reporting",
    version="0.4.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "llm_mode": settings.llm_mode,
        "last_llm_error": llm_client_status(),
        "accounts_count": len(store.accounts),
        "associates_count": len(store.associates),
    }


def llm_client_status() -> str:
    from app.services.llm_client import llm_client
    return llm_client.last_error


# ---------------------------------------------------------------------------
# Authentication & Role-Based Authorization
# ---------------------------------------------------------------------------
@app.get("/api/auth/status")
def api_auth_status():
    return {"has_users": has_registered_users()}


@app.post("/api/auth/register", response_model=AuthResponse)
def api_register(req: RegisterRequest):
    auth = register_user(req)
    ensure_user_profile(auth.user, account_id="")
    return auth


@app.post("/api/auth/login", response_model=AuthResponse)
def api_login(req: LoginRequest):
    auth = authenticate_user(req)
    # Start each fresh Sign In with dynamic clean JD state (no leftover previous-session JD)
    for acc_id in [k for k, v in store.accounts.items() if v.owner_user_id == auth.user.user_id]:
        del store.accounts[acc_id]
    ensure_user_profile(auth.user, account_id="")
    return auth


@app.get("/api/auth/me", response_model=UserPublic)
def api_me(user: UserPublic = Depends(get_current_user)):
    return user


@app.get("/api/auth/managers", response_model=list[UserPublic])
def api_list_managers():
    """Public list of registered Managers so Associates must select 1 Manager during Sign Up."""
    return list_managers()


@app.get("/api/auth/users", response_model=list[UserPublic])
def api_list_users(_: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin"))):
    return list_all_users()


@app.get("/api/demo/state")
def get_workspace_state(user: UserPublic = Depends(get_current_user)):
    my_profile = ensure_user_profile(user)
    user_accounts = [acc for acc in store.accounts.values() if acc.owner_user_id == user.user_id]
    if user.role == "admin":
        associates = list(store.associates.values())
    elif user.role in MANAGER_ROLES:
        team_users = list_employees_for_manager(user.user_id)
        associates = [ensure_user_profile(emp, account_id="") for emp in team_users]
    else:
        associates = [my_profile]
    return {
        "accounts": user_accounts,
        "associates": associates,
        "my_profile": my_profile,
        "llm_mode": get_settings().llm_mode,
    }


# ---------------------------------------------------------------------------
# Persistent User Profile Management
# ---------------------------------------------------------------------------
def _to_user_profile_response(user: UserPublic, prof: AssociateDeltaProfile) -> UserProfileResponse:
    acps = compute_acps(prof.associate_id, prof.account_id)
    mgr = get_user_by_id(user.manager_id) if user.manager_id else None
    verified = list_skill_verifications(prof.associate_id)
    return UserProfileResponse(
        user_id=user.user_id,
        associate_id=prof.associate_id,
        name=prof.name,
        username=user.username,
        email=user.email,
        user_role=user.role,
        manager_id=user.manager_id,
        manager_name=mgr.name if mgr else None,
        manager_email=mgr.email if mgr else None,
        manager_username=mgr.username if mgr else None,
        job_role=prof.role,
        experience_years=prof.experience_years,
        skills=prof.current_skills,
        verified_skills=verified,
        resume_summary=prof.resume_summary,
        account_id=prof.account_id,
        overall_match_score=prof.overall_match_score,
        acps_score=acps,
        updated_at=prof.updated_at,
    )


@app.get("/api/profile/me", response_model=UserProfileResponse)
def api_get_my_profile(user: UserPublic = Depends(get_current_user)):
    prof = ensure_user_profile(user)
    return _to_user_profile_response(user, prof)


@app.put("/api/profile/me", response_model=UserProfileResponse)
def api_update_my_profile(
    req: UserProfileUpdateRequest,
    user: UserPublic = Depends(get_current_user),
):
    current = ensure_user_profile(user)
    target_acc_id = req.account_id if (req.account_id and store.get_account(req.account_id)) else current.account_id
    if target_acc_id and not store.get_account(target_acc_id):
        target_acc_id = next(iter(store.accounts.keys()), "")

    cleaned_skills = {
        k.strip(): max(0, min(100, int(v)))
        for k, v in req.skills.items()
        if k.strip()
    }

    skill_state = store.bkt_skill_state.setdefault(current.associate_id, {})
    for sk, val in cleaned_skills.items():
        skill_state[sk] = max(skill_state.get(sk, 0.0), round(max(0.15, min(0.92, val / 100.0)), 4))

    updated = profile_associate_delta(
        AssociateProfileRequest(
            associate_id=current.associate_id,
            name=req.name.strip(),
            role=req.role.strip(),
            experience_years=req.experience_years,
            account_id=target_acc_id,
            current_skills=cleaned_skills,
            resume_summary=req.resume_summary.strip() or current.resume_summary,
            git_commit_summary=current.git_commit_summary,
        )
    )
    update_user_profile_link(user.email, name=req.name.strip(), linked_associate_id=updated.associate_id)
    return _to_user_profile_response(user, updated)


# ---------------------------------------------------------------------------
# Step 1: Account Digital Twin Ingestion (JSON + Validated PDF/DOCX/TXT Upload)
# ---------------------------------------------------------------------------
@app.post("/api/account/ingest", response_model=AccountTwin)
def api_ingest_account(
    req: AccountIngestRequest,
    user: UserPublic = Depends(get_current_user),
):
    try:
        twin = ingest_account_twin(req, owner_user_id=user.user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ensure_user_profile(user, account_id=twin.account_id)
    return twin


@app.post("/api/account/ingest-file", response_model=AccountTwin)
async def api_ingest_account_file(
    account_name: str = Form("Custom Client Role"),
    industry: str = Form("Enterprise Technology"),
    typed_skills: str = Form(""),
    jd_text: str = Form(""),
    file: Optional[UploadFile] = File(None),
    user: UserPublic = Depends(get_current_user),
):
    has_file = file is not None and bool(file.filename)
    extracted_text = jd_text.strip()
    if has_file:
        raw_bytes = await file.read()
        try:
            file_text = extract_text_from_upload(file.filename, raw_bytes)
            parsed = parse_jd_document(file_text, typed_skills=[s.strip() for s in typed_skills.split(",") if s.strip()], from_file=True)
            await validate_document_with_llm(file_text, "job_description")
            if extracted_text:
                extra = parse_jd_document(extracted_text, from_file=False)
                parsed["tech_stack"] = list(dict.fromkeys(parsed["tech_stack"] + extra["tech_stack"]))
                parsed["jd_requirements"] = (parsed["jd_requirements"] + extra["jd_requirements"])[:8]
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        skills_list = [s.strip() for s in typed_skills.split(",") if s.strip()]
        if not extracted_text and not skills_list:
            raise HTTPException(
                status_code=400,
                detail="Please upload a valid JD file (.pdf, .docx, .txt) or enter at least one skill.",
            )
        try:
            parsed = parse_jd_document(extracted_text, typed_skills=skills_list, from_file=False)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    twin = ingest_account_twin(
        AccountIngestRequest(
            account_name=account_name.strip() or "Custom Client Role",
            industry=industry.strip() or "Enterprise Technology",
            tech_stack=parsed["tech_stack"],
            jd_requirements=parsed["jd_requirements"],
        ),
        owner_user_id=user.user_id,
    )
    twin.verification_notes = parsed.get("verification_notes", [])
    store.save_account(twin)
    ensure_user_profile(user, account_id=twin.account_id)
    return twin


@app.get("/api/account/{account_id}", response_model=AccountTwin)
def api_get_account(account_id: str, _: UserPublic = Depends(get_current_user)):
    acc = store.get_account(account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")
    return acc


@app.delete("/api/account/{account_id}")
def api_delete_account(account_id: str, _: UserPublic = Depends(get_current_user)):
    if account_id not in store.accounts:
        raise HTTPException(status_code=404, detail="Account not found")
    del store.accounts[account_id]
    next_acc_id = next(iter(store.accounts.keys()), "")
    for assoc in list(store.associates.values()):
        if assoc.account_id == account_id:
            profile_associate_delta(
                AssociateProfileRequest(
                    associate_id=assoc.associate_id,
                    name=assoc.name,
                    role=assoc.role,
                    experience_years=assoc.experience_years,
                    account_id=next_acc_id,
                    current_skills=assoc.current_skills,
                    resume_summary=assoc.resume_summary,
                    git_commit_summary=assoc.git_commit_summary,
                )
            )
    store._persist()
    return {"deleted": account_id}


# ---------------------------------------------------------------------------
# Step 2: Associate Delta Profiler (JSON + Validated PDF/DOCX/TXT Resume)
# ---------------------------------------------------------------------------
@app.post("/api/associate/profile", response_model=AssociateDeltaProfile)
def api_profile_associate(
    req: AssociateProfileRequest,
    user: UserPublic = Depends(get_current_user),
):
    try:
        prof = profile_associate_delta(req)
        if not req.associate_id and user.role == "associate":
            update_user_profile_link(user.email, linked_associate_id=prof.associate_id)
        return prof
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/associate/profile-file", response_model=AssociateDeltaProfile)
async def api_profile_associate_file(
    account_id: str = Form(""),
    name: str = Form(""),
    role: str = Form("Software Engineer"),
    associate_id: str = Form(""),
    typed_skills_json: str = Form("{}"),
    resume_text: str = Form(""),
    git_commits_text: str = Form(""),
    file: Optional[UploadFile] = File(None),
    user: UserPublic = Depends(get_current_user),
):
    try:
        typed_skills = json.loads(typed_skills_json) if typed_skills_json.strip() else {}
        if not isinstance(typed_skills, dict):
            typed_skills = {}
    except json.JSONDecodeError:
        typed_skills = {}

    has_file = file is not None and bool(file.filename)
    extracted_text = resume_text.strip()
    if has_file:
        raw_bytes = await file.read()
        try:
            file_text = extract_text_from_upload(file.filename, raw_bytes)
            parsed = parse_resume_document(file_text, typed_skills=typed_skills, from_file=True)
            await validate_document_with_llm(file_text, "resume")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        if not extracted_text and not typed_skills:
            raise HTTPException(
                status_code=400,
                detail="Please upload a valid Resume (.pdf, .docx, .txt) or add at least one skill.",
            )
        parsed = parse_resume_document(extracted_text, typed_skills=typed_skills, from_file=False)

    commits = [ln.strip() for ln in git_commits_text.splitlines() if ln.strip()]
    target_id = associate_id.strip() or user.linked_associate_id or f"prof-{user.user_id}"

    try:
        prof = profile_associate_delta(
            AssociateProfileRequest(
                associate_id=target_id,
                name=name.strip() or user.name,
                role=role.strip() or "Software Engineer",
                experience_years=parsed["experience_years"],
                account_id=account_id,
                current_skills=parsed["skills"],
                resume_summary=parsed["resume_summary"] or "Skills added via profile.",
                git_commit_summary=commits,
            )
        )
        prof.verification_notes = parsed.get("verification_notes", [])
        store.save_associate(prof)
        return prof
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/associate/{associate_id}", response_model=AssociateDeltaProfile)
def api_get_associate(associate_id: str, _: UserPublic = Depends(get_current_user)):
    assoc = store.get_associate(associate_id)
    if not assoc:
        raise HTTPException(status_code=404, detail="Associate not found")
    return assoc


# ---------------------------------------------------------------------------
# Step 3: Adaptive ELAI Micro-Prep (0% Intro -> 75%+ Advanced, 6+ Flashcards)
# ---------------------------------------------------------------------------
@app.post("/api/prep/elai", response_model=ElaiCapsule)
async def api_generate_elai(
    req: ElaiPrepRequest,
    _: UserPublic = Depends(get_current_user),
):
    try:
        return await generate_elai_capsule(req)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Authenticated 5-10 Skill MCQ Quiz Engine
# ---------------------------------------------------------------------------
@app.post("/api/mcq/generate", response_model=MCQQuizResponse)
async def api_generate_mcq(
    req: MCQGenerateRequest,
    user: UserPublic = Depends(get_current_user),
):
    try:
        return await generate_mcq_quiz(req, owner_user_id=user.user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/mcq/submit", response_model=MCQSubmitResponse)
def api_submit_mcq(
    req: MCQSubmitRequest,
    user: UserPublic = Depends(get_current_user),
):
    try:
        return submit_mcq_quiz(req, user_id=user.user_id, user_role=user.role)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# 20-Day Internal Hiring Study Schedule
# ---------------------------------------------------------------------------
@app.post("/api/schedule/generate", response_model=StudyScheduleResponse)
def api_generate_schedule(
    req: ScheduleGenerateRequest,
    user: UserPublic = Depends(get_current_user),
):
    prof = ensure_user_profile(user, account_id=req.account_id)
    try:
        sched = generate_study_schedule(prof.associate_id, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    create_notification(
        user_id=user.user_id,
        category="today_plan",
        title=f"{sched.total_days}-Day Study Plan Ready",
        message=f"Day 1 starts today ({sched.start_date}) with {sched.plan[0].skill_topic} ({sched.plan[0].level_tier}).",
        action_tab="schedule",
        action_skill=sched.plan[0].skill_topic,
    )
    return sched


@app.get("/api/schedule/me", response_model=Optional[StudyScheduleResponse])
def api_get_my_schedule(user: UserPublic = Depends(get_current_user)):
    prof = ensure_user_profile(user)
    return get_study_schedule(prof.associate_id)


@app.post("/api/schedule/day/{day_number}/complete", response_model=StudyScheduleResponse)
def api_complete_schedule_day(
    day_number: int,
    user: UserPublic = Depends(get_current_user),
):
    prof = ensure_user_profile(user)
    updated = update_schedule_day_progress(prof.associate_id, day_number, reading_completed=True)
    if not updated:
        raise HTTPException(status_code=404, detail="No study schedule found.")
    return updated


# ---------------------------------------------------------------------------
# Internal Interview Slot Booking
# ---------------------------------------------------------------------------
@app.get("/api/slots/available")
def api_available_slots(
    date: Optional[str] = Query(default=None),
    _: UserPublic = Depends(get_current_user),
):
    try:
        return get_available_slots(date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/slots/book", response_model=InterviewSlot)
def api_book_slot(
    req: SlotBookRequest,
    user: UserPublic = Depends(get_current_user),
):
    prof = ensure_user_profile(user, account_id=req.account_id)
    try:
        slot = book_interview_slot(prof.associate_id, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    create_notification(
        user_id=user.user_id,
        category="slot",
        title=f"Interview Slot Confirmed: {slot.slot_date} at {slot.slot_time}",
        message=f"Your {slot.panel_type} session is scheduled. Proctoring will be enabled.",
        action_tab="schedule",
    )
    return slot


@app.get("/api/slots/me", response_model=list[InterviewSlot])
def api_my_slots(user: UserPublic = Depends(get_current_user)):
    prof = ensure_user_profile(user)
    return list_user_slots(prof.associate_id)


@app.post("/api/slots/{slot_id}/launch")
def api_launch_slot(slot_id: str, user: UserPublic = Depends(get_current_user)):
    prof = ensure_user_profile(user)
    try:
        result = check_slot_launch_eligibility(prof.associate_id, slot_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not result["can_launch"]:
        raise HTTPException(status_code=403, detail=result["message"])
    return result


@app.delete("/api/slots/{slot_id}")
def api_cancel_slot(slot_id: str, user: UserPublic = Depends(get_current_user)):
    prof = ensure_user_profile(user)
    ok = cancel_interview_slot(prof.associate_id, slot_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Slot not found")
    return {"cancelled": slot_id}


# ---------------------------------------------------------------------------
# Notifications Center
# ---------------------------------------------------------------------------
@app.get("/api/notifications/me", response_model=list[NotificationItem])
def api_my_notifications(user: UserPublic = Depends(get_current_user)):
    prof = ensure_user_profile(user)
    return get_user_notifications(user.user_id, prof.associate_id)


@app.post("/api/notifications/{notif_id}/read")
def api_read_notification(notif_id: str, user: UserPublic = Depends(get_current_user)):
    mark_notification_read(user.user_id, notif_id)
    return {"ok": True}


@app.post("/api/notifications/mark-all-read")
def api_read_all_notifications(user: UserPublic = Depends(get_current_user)):
    mark_all_notifications_read(user.user_id)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Step 4: Sandbox Execution + Proctored MAD-HAC Debate & AST Engine
# ---------------------------------------------------------------------------
@app.post("/api/proctor/analyze-frame", response_model=ProctorFrameResponse)
async def api_proctor_analyze_frame(
    req: ProctorFrameRequest,
    _: UserPublic = Depends(get_current_user),
):
    return await analyze_proctor_frame(req.image_base64)


@app.post("/api/sandbox/run", response_model=SandboxResult)
def api_run_sandbox(
    req: SandboxRunRequest,
    _: UserPublic = Depends(get_current_user),
):
    return run_code_sandbox(language=req.language, code=req.code, test_cases=req.test_cases)


@app.post("/api/interview/evaluate", response_model=InterviewEvaluationResponse)
async def api_evaluate_interview(
    req: InterviewEvaluateRequest,
    user: UserPublic = Depends(get_current_user),
):
    associate = store.get_associate(req.associate_id)
    account = store.get_account(req.account_id)
    if not associate or not account:
        raise HTTPException(status_code=404, detail="Associate or Account not found")

    sandbox_res = run_code_sandbox(
        language=req.language,
        code=req.code,
        test_cases=req.test_cases,
    )
    debate_rounds, verdict = await run_mad_hac_debate(req, sandbox_res)

    proctoring = req.proctoring or ProctoringReport()
    if proctoring.enabled and (proctoring.tab_switches > 0 or proctoring.face_alerts > 0 or proctoring.device_alerts > 0):
        verdict.rationale += (
            f" (Proctoring integrity {proctoring.integrity_score}%: "
            f"{proctoring.tab_switches} tab switch(es), {proctoring.face_alerts} camera/person alert(s), "
            f"{proctoring.device_alerts} phone/earbud alert(s).)"
        )

    bkt_update = update_bkt_after_evaluation(
        associate_id=req.associate_id,
        account_id=req.account_id,
        skill_topic=req.skill_topic,
        consensus_score=verdict.consensus_score,
    )

    evaluation = InterviewEvaluationResponse(
        evaluation_id=f"eval-{uuid.uuid4().hex[:6]}",
        associate_id=req.associate_id,
        account_id=req.account_id,
        skill_topic=req.skill_topic,
        sandbox_result=sandbox_res,
        debate_rounds=debate_rounds,
        meta_supervisor=verdict,
        bkt_update=bkt_update,
        proctoring=proctoring,
    )
    store.add_evaluation(evaluation)

    if req.schedule_day is not None:
        update_schedule_day_progress(
            req.associate_id,
            req.schedule_day,
            reading_completed=True,
            assessment_score=verdict.consensus_score,
        )

    create_notification(
        user_id=user.user_id,
        category="score",
        title=f"{req.skill_topic} Assessment: {verdict.consensus_score}% ({verdict.decision})",
        message=f"Updated Readiness Score (ACPS): {bkt_update.acps_score}%. {verdict.next_step}",
        action_tab="dashboard" if verdict.decision == "PASS" else "elai",
        action_skill=req.skill_topic,
    )
    return evaluation


# ---------------------------------------------------------------------------
# Step 5: Readiness Gatekeeper, PDF Report & Dashboard
# ---------------------------------------------------------------------------
@app.get("/api/readiness/{associate_id}", response_model=ReadinessDashboardResponse)
def api_get_readiness(
    associate_id: str,
    _: UserPublic = Depends(get_current_user),
):
    try:
        return build_readiness_dashboard(associate_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/readiness/{associate_id}/report.pdf")
def api_download_readiness_pdf(
    associate_id: str,
    _: UserPublic = Depends(get_current_user),
):
    try:
        dashboard = build_readiness_dashboard(associate_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    pdf_bytes = generate_readiness_pdf(dashboard)
    safe_name = dashboard.associate_name.replace(" ", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_Readiness_Report.pdf"'},
    )


@app.post("/api/readiness/{associate_id}/deploy", response_model=ReadinessDashboardResponse)
def api_deploy_decision(
    associate_id: str,
    req: DeployDecisionRequest,
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    if not store.get_associate(associate_id):
        raise HTTPException(status_code=404, detail="Associate not found")
    linked_emp = get_user_by_associate_id(associate_id)
    if linked_emp and user.role != "admin" and linked_emp.manager_id != user.user_id:
        raise HTTPException(
            status_code=403,
            detail="Access denied: only this associate's assigned Manager can approve deployment.",
        )
    store.set_deployment_approval(associate_id, req.approved)
    return build_readiness_dashboard(associate_id)


# ---------------------------------------------------------------------------
# Manager Team Management, Employee Dashboard & Skill Verification
# ---------------------------------------------------------------------------
@app.get("/api/manager/employees")
def api_manager_list_employees(
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    return {"employees": get_manager_employees_summary(user)}


@app.post("/api/manager/employees", response_model=UserPublic)
def api_manager_add_employee(
    req: ManagerAddEmployeeRequest,
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    return add_employee_under_manager(user, req)


@app.get("/api/manager/available-associates")
def api_manager_available_associates(
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    return {"associates": list_assignable_associates(user)}


@app.post("/api/manager/employees/assign", response_model=UserPublic)
def api_manager_assign_employee(
    req: ManagerAssignEmployeeRequest,
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    return assign_existing_employee_to_manager(user, req.user_id)


@app.get("/api/manager/employees/{associate_id}/readiness", response_model=ReadinessDashboardResponse)
def api_manager_employee_readiness(
    associate_id: str,
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    emp = assert_manager_owns_employee(user, associate_id)
    ensure_user_profile(emp, account_id="")
    return build_readiness_dashboard(associate_id)


@app.post("/api/manager/employees/{associate_id}/verify-skill", response_model=SkillVerificationItem)
def api_manager_verify_skill(
    associate_id: str,
    req: VerifySkillRequest,
    user: UserPublic = Depends(require_roles("manager", "delivery_manager", "admin")),
):
    return verify_employee_skill(user, associate_id, req)
