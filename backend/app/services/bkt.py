from app.config import get_settings
from app.schemas import (
    BKTPoint,
    BKTUpdate,
    EvaluationSummary,
    ReadinessDashboardResponse,
    SkillHeatmapItem,
    utc_now_iso,
)
from app.store import store


P_TRANSIT = 0.25
P_GUESS = 0.12
P_SLIP = 0.08


def bkt_posterior(prior_p: float, correct: bool, score_ratio: float) -> float:
    prior = max(0.05, min(0.98, prior_p))
    if correct:
        num = prior * (1.0 - P_SLIP)
        den = num + (1.0 - prior) * P_GUESS
        posterior_obs = num / den if den > 0 else prior
        updated = posterior_obs + (1.0 - posterior_obs) * P_TRANSIT
    else:
        num = prior * P_SLIP
        den = num + (1.0 - prior) * (1.0 - P_GUESS)
        posterior_obs = num / den if den > 0 else prior
        partial_transit = P_TRANSIT * max(0.0, (score_ratio - 0.5) * 0.6)
        updated = posterior_obs + (1.0 - posterior_obs) * partial_transit

    return round(max(0.05, min(0.99, updated)), 4)


def _skill_matches_jd(skill_name: str, jd_skills: list[str]) -> bool:
    s = (skill_name or "").strip().lower()
    if not s:
        return False
    for jd in jd_skills:
        j = jd.strip().lower()
        if s == j or s in j or j in s:
            return True
    return False


def _has_any_assessment(associate_id: str, jd_skills: list[str] | None = None) -> bool:
    evals = store.get_evaluations(associate_id)
    hist = store.bkt_history.get(associate_id, [])
    if jd_skills:
        return any(_skill_matches_jd(ev.skill_topic, jd_skills) for ev in evals) or any(
            _skill_matches_jd(pt.skill, jd_skills) for pt in hist
        )
    return bool(evals) or bool(hist)


def compute_acps(associate_id: str, account_id: str) -> float:
    """Compute verified Readiness Score (ACPS). Returns 0.0 until at least 1 JD-skill assessment is submitted."""
    account = store.get_account(account_id) if account_id else None
    if not account or not account.skill_rubric:
        return 0.0
    jd_skills = [item.skill for item in account.skill_rubric]
    if not _has_any_assessment(associate_id, jd_skills):
        return 0.0

    skill_state = store.bkt_skill_state.get(associate_id, {})
    assessed_skills = {
        pt.skill.lower()
        for pt in store.bkt_history.get(associate_id, [])
        if _skill_matches_jd(pt.skill, jd_skills)
    }
    assessed_skills |= {
        ev.skill_topic.lower()
        for ev in store.get_evaluations(associate_id)
        if _skill_matches_jd(ev.skill_topic, jd_skills)
    }

    total_w = sum(item.weight for item in account.skill_rubric) or 1.0
    weighted_prob = 0.0
    for item in account.skill_rubric:
        is_tested = any(
            item.skill.lower() == sk or item.skill.lower() in sk or sk in item.skill.lower()
            for sk in assessed_skills
        )
        p_val = skill_state.get(item.skill, 0.15) if is_tested else 0.0
        weighted_prob += p_val * item.weight
    return round((weighted_prob / total_w) * 100.0, 1)


def update_bkt_after_evaluation(
    associate_id: str,
    account_id: str,
    skill_topic: str,
    consensus_score: float,
) -> BKTUpdate:
    settings = get_settings()
    skill_state = store.bkt_skill_state.setdefault(associate_id, {})

    canonical_skill = skill_topic
    account = store.get_account(account_id) if account_id else None
    if account:
        for item in account.skill_rubric:
            if item.skill.lower() == skill_topic.lower() or skill_topic.lower() in item.skill.lower():
                canonical_skill = item.skill
                break

    prior = skill_state.get(canonical_skill, 0.25)
    observation_correct = consensus_score >= settings.readiness_threshold
    posterior = bkt_posterior(prior, observation_correct, consensus_score / 100.0)
    skill_state[canonical_skill] = posterior

    history = store.bkt_history.setdefault(associate_id, [])
    history.append(
        BKTPoint(
            step=len(history) + 1,
            skill=canonical_skill,
            p_known=posterior,
            acps_score=0.0,  # computed right below now that history is non-empty
            consensus_score=consensus_score,
            timestamp=utc_now_iso(),
        )
    )
    acps = compute_acps(associate_id, account_id)
    history[-1].acps_score = acps
    store._persist()

    return BKTUpdate(
        skill=canonical_skill,
        prior_p_known=round(prior, 4),
        posterior_p_known=posterior,
        observation_correct=observation_correct,
        acps_score=acps,
    )


def build_readiness_dashboard(associate_id: str) -> ReadinessDashboardResponse:
    settings = get_settings()
    associate = store.get_associate(associate_id)
    if not associate:
        raise ValueError(f"Profile '{associate_id}' not found.")

    from app.services.auth_service import get_user_by_associate_id, get_user_by_id
    from app.services.manager_service import list_skill_verifications

    emp_user = get_user_by_associate_id(associate_id)
    mgr_id = emp_user.manager_id if emp_user else None
    mgr_user = get_user_by_id(mgr_id) if mgr_id else None
    mgr_name = mgr_user.name if mgr_user else None
    mgr_email = mgr_user.email if mgr_user else None
    mgr_username = mgr_user.username if mgr_user else None
    verified_skills = list_skill_verifications(associate_id)

    account = store.get_account(associate.account_id) if associate.account_id else None
    if not account:
        return ReadinessDashboardResponse(
            associate_id=associate.associate_id,
            associate_name=associate.name,
            role=associate.role,
            manager_id=mgr_id,
            manager_name=mgr_name,
            manager_email=mgr_email,
            manager_username=mgr_username,
            account_id="",
            account_name="No Job Description Added Yet",
            acps_score=0.0,
            readiness_status="Needs Remediation",
            threshold=settings.readiness_threshold,
            deployment_approved=store.deployment_approvals.get(associate_id, False),
            recommendation="Add a Job Description and your skills/resume in Step 1 to generate your readiness score.",
            skill_heatmap=[],
            bkt_history=store.bkt_history.get(associate_id, []),
            recent_evaluations=[],
            verified_skills=verified_skills,
            current_skills=associate.current_skills,
            last_updated_at=associate.updated_at,
        )

    jd_skills = [item.skill for item in account.skill_rubric]
    has_assessed = _has_any_assessment(associate_id, jd_skills)
    skill_state = store.bkt_skill_state.get(associate_id, {})
    acps = compute_acps(associate_id, account.account_id)

    assessed_skills = {
        pt.skill.lower()
        for pt in store.bkt_history.get(associate_id, [])
        if _skill_matches_jd(pt.skill, jd_skills)
    }
    assessed_skills |= {
        ev.skill_topic.lower()
        for ev in store.get_evaluations(associate_id)
        if _skill_matches_jd(ev.skill_topic, jd_skills)
    }

    has_input = bool(associate.current_skills) or has_assessed
    heatmap: list[SkillHeatmapItem] = []
    critical_below_bar = False
    if has_input:
        for item in account.skill_rubric:
            is_tested = any(
                item.skill.lower() == sk or item.skill.lower() in sk or sk in item.skill.lower()
                for sk in assessed_skills
            )
            bkt_p = round(skill_state.get(item.skill, 0.0) * 100.0, 1) if is_tested else 0.0
            curr_level = associate.current_skills.get(item.skill, 0)
            if bkt_p >= 80.0:
                status = "Ready"
            elif bkt_p >= 60.0:
                status = "Borderline"
            else:
                status = "Gap"
            if item.critical and bkt_p < 70.0:
                critical_below_bar = True

            heatmap.append(
                SkillHeatmapItem(
                    skill=item.skill,
                    weight=item.weight,
                    target_level=item.target_proficiency,
                    current_level=curr_level,
                    bkt_mastery=bkt_p,
                    status=status,
                )
            )

    is_ready = bool(heatmap) and has_assessed and acps >= settings.readiness_threshold and not critical_below_bar
    readiness_status = "Ready for Client" if is_ready else "Needs Remediation"

    if not has_input:
        recommendation = "Upload your resume or add your skills in Step 1 to begin."
    elif not has_assessed:
        recommendation = "No assessments submitted yet (0% verified). Complete an assessment in Step 4 to calculate your Readiness Score."
    elif is_ready:
        recommendation = (
            f"{associate.name} exceeds the {settings.readiness_threshold}% clearance threshold "
            f"({acps}%) with all required skills verified."
        )
    else:
        weakest = sorted(heatmap, key=lambda x: x.bkt_mastery)[:2]
        weak_names = ", ".join(w.skill for w in weakest)
        recommendation = (
            f"Current score is {acps}% (target {settings.readiness_threshold}%). Practice and pass assessments on: {weak_names}."
        )

    evals = [
        EvaluationSummary(
            evaluation_id=ev.evaluation_id,
            skill_topic=ev.skill_topic,
            language=ev.sandbox_result.ast_report.language,
            consensus_score=ev.meta_supervisor.consensus_score,
            decision=ev.meta_supervisor.decision,
            code_passed=ev.sandbox_result.passed,
            proctored=ev.proctoring.enabled,
            integrity_score=ev.proctoring.integrity_score,
            created_at=ev.created_at,
        )
        for ev in reversed(store.get_evaluations(associate_id))
        if _skill_matches_jd(ev.skill_topic, jd_skills)
    ]

    jd_bkt_history = [
        pt for pt in store.bkt_history.get(associate_id, []) if _skill_matches_jd(pt.skill, jd_skills)
    ]

    from app.services.schedule_service import get_study_schedule
    from app.services.slot_service import list_user_slots

    sched = get_study_schedule(associate_id)
    slots = list_user_slots(associate_id)
    slot_summary = f"{slots[0].slot_date} at {slots[0].slot_time}" if slots else None

    return ReadinessDashboardResponse(
        associate_id=associate.associate_id,
        associate_name=associate.name,
        role=associate.role,
        manager_id=mgr_id,
        manager_name=mgr_name,
        manager_email=mgr_email,
        manager_username=mgr_username,
        account_id=account.account_id,
        account_name=account.account_name,
        acps_score=acps,
        readiness_status=readiness_status,
        threshold=settings.readiness_threshold,
        deployment_approved=store.deployment_approvals.get(associate_id, False),
        recommendation=recommendation,
        skill_heatmap=heatmap,
        bkt_history=jd_bkt_history,
        recent_evaluations=evals,
        verified_skills=verified_skills,
        current_skills=associate.current_skills,
        last_updated_at=associate.updated_at,
        schedule_completed_days=sched.completed_days if sched else 0,
        schedule_total_days=sched.total_days if sched else 0,
        booked_slot_summary=slot_summary,
    )
