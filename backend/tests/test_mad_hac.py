import pytest

from app.schemas import InterviewEvaluateRequest
from app.services.mad_hac import run_mad_hac_debate
from app.services.sandbox import run_code_sandbox


@pytest.mark.asyncio
async def test_mad_hac_passes_strong_answer_and_passing_code():
    code = (
        "def validate_jwt_claims(payload: dict, expected_issuer: str, now_ts: int) -> dict:\n"
        "    if not isinstance(payload, dict):\n"
        "        raise ValueError('Invalid payload')\n"
        "    for f in ('sub', 'iss', 'exp'):\n"
        "        if f not in payload:\n"
        "            raise ValueError('Missing claim')\n"
        "    if payload['iss'] != expected_issuer:\n"
        "        raise ValueError('Bad issuer')\n"
        "    if payload['exp'] <= now_ts:\n"
        "        raise ValueError('Expired')\n"
        "    return {'valid': True, 'sub': payload['sub']}\n"
    )
    tests = [
        "assert validate_jwt_claims({'sub': 'u1', 'iss': 'bfsi', 'exp': 200}, 'bfsi', 100)['valid'] is True",
        "try:\n    validate_jwt_claims({'sub': 'u1', 'iss': 'bfsi', 'exp': 50}, 'bfsi', 100)\n    assert False\nexcept ValueError:\n    pass",
    ]
    sandbox = run_code_sandbox("python", code, tests)
    req = InterviewEvaluateRequest(
        associate_id="assoc-aarav",
        account_id="acc-tier1-bfsi",
        skill_topic="Spring Security JWT",
        question="How do you harden stateless JWT validation in Spring Security?",
        candidate_answer=(
            "We validate JWT signatures and claims inside a stateless OncePerRequestFilter before the auth filter. "
            "We verify RS256 signature, strict issuer iss and exp checks, enforce RBAC roles, and use short TTLs with a Redis jti denylist for immediate revocation."
        ),
        code=code,
        language="python",
        test_cases=tests,
    )

    rounds, verdict = await run_mad_hac_debate(req, sandbox)
    assert 1 <= len(rounds) <= 2
    assert verdict.consensus_score >= 85.0
    assert verdict.decision == "PASS"
    assert verdict.remediation_triggered is False


@pytest.mark.asyncio
async def test_mad_hac_triggers_remediation_on_handwaving_and_missing_guards():
    weak_code = "def validate_jwt_claims(p, iss, now):\n    return {'valid': True}\n"
    tests = [
        "try:\n    validate_jwt_claims({'sub': 'u1', 'iss': 'evil', 'exp': 10}, 'bfsi', 100)\n    assert False\nexcept ValueError:\n    pass"
    ]
    sandbox = run_code_sandbox("python", weak_code, tests)
    req = InterviewEvaluateRequest(
        associate_id="assoc-aarav",
        account_id="acc-tier1-bfsi",
        skill_topic="Spring Security JWT",
        question="How do you harden stateless JWT validation?",
        candidate_answer="Just use JWT tokens.",
        code=weak_code,
        language="python",
        test_cases=tests,
    )

    rounds, verdict = await run_mad_hac_debate(req, sandbox)
    assert len(rounds) == 2
    assert len(rounds[0].critic_flags) >= 2
    assert verdict.consensus_score < 85.0
    assert verdict.decision == "REMEDIATE"
    assert verdict.remediation_triggered is True
    assert verdict.remediation_skill == "Spring Security JWT"
