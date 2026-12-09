from app.schemas import AccountIngestRequest, AssociateProfileRequest
from app.services.bkt import bkt_posterior, build_readiness_dashboard, update_bkt_after_evaluation
from app.services.twin_service import ingest_account_twin, profile_associate_delta
from app.store import store


def test_bkt_posterior_increases_on_pass_and_decreases_on_weak_fail():
    p_up = bkt_posterior(0.40, correct=True, score_ratio=0.92)
    assert p_up > 0.70

    p_down = bkt_posterior(0.60, correct=False, score_ratio=0.30)
    assert p_down < 0.30


def test_bkt_updates_acps_and_readiness_dashboard():
    store.accounts.clear()
    store.associates.clear()
    store.bkt_skill_state.clear()
    store.bkt_history.clear()

    acc = ingest_account_twin(
        AccountIngestRequest(
            account_id="acc-test-bkt",
            account_name="Test Cloud Account",
            tech_stack=["Spring Security JWT", "Async Concurrency", "Python"],
            jd_requirements=["Stateless JWT auth and bounded concurrency."],
        )
    )
    prof = profile_associate_delta(
        AssociateProfileRequest(
            associate_id="assoc-test-bkt",
            name="Test Candidate",
            role="Software Engineer",
            experience_years=3.0,
            account_id=acc.account_id,
            current_skills={"Spring Security JWT": 35, "Async Concurrency": 45, "Python": 75},
        )
    )

    before = build_readiness_dashboard(prof.associate_id)
    assert before.acps_score == 0.0
    assert before.readiness_status == "Needs Remediation"

    upd = update_bkt_after_evaluation(
        associate_id=prof.associate_id,
        account_id=acc.account_id,
        skill_topic="Spring Security JWT",
        consensus_score=91.0,
    )
    assert upd.observation_correct is True
    assert upd.posterior_p_known > upd.prior_p_known
    assert upd.acps_score > before.acps_score
