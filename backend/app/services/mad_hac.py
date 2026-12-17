import re

from app.config import get_settings
from app.schemas import (
    DebateRound,
    InterviewEvaluateRequest,
    MetaSupervisorVerdict,
    SandboxResult,
)
from app.services.llm_client import llm_client


TOPIC_RUBRIC_SIGNALS: dict[str, list[str]] = {
    "spring security jwt": [
        "filter", "onceperrequestfilter", "stateless", "exp", "issuer", "iss",
        "rbac", "signature", "rs256", "jti", "redis", "denylist", "role", "revocation",
    ],
    "spring boot": [
        "controller", "service", "exception", "validation", "bean", "stateless",
        "transaction", "dto", "repository", "illegalargumentexception", "http",
    ],
    "java": [
        "class", "exception", "illegalargumentexception", "null", "try", "catch",
        "collection", "map", "list", "interface", "immutable", "thread",
    ],
    "async concurrency": [
        "semaphore", "bounded", "pool", "lock", "optimistic", "idempoten",
        "timeout", "race", "cancel", "exception", "gather", "backpressure", "try",
    ],
    "kafka event streaming": [
        "idempoten", "offset", "partition", "key", "dlq", "dead-letter",
        "dedup", "retry", "backoff", "at-least-once", "outbox", "persistence",
    ],
    "data visualization": [
        "matplotlib", "seaborn", "pyplot", "subplots", "label", "title", "legend",
        "axis", "chart", "empty", "validation", "distribution", "outlier",
    ],
    "matplotlib": [
        "matplotlib", "pyplot", "subplots", "ax", "xlabel", "ylabel", "title",
        "figure", "legend", "empty", "validation", "tight_layout",
    ],
    "seaborn": [
        "seaborn", "barplot", "lineplot", "heatmap", "matplotlib", "ax", "title",
        "label", "distribution", "empty", "validation",
    ],
    "git": [
        "branch", "checkout", "switch", "fetch", "rebase", "merge", "commit",
        "pull request", "conflict", "status", "force-with-lease", "origin",
    ],
    "github": [
        "branch", "pull request", "pr", "review", "commit", "rebase", "merge",
        "conflict", "fetch", "protected", "ci", "status",
    ],
    "sql": [
        "select", "join", "group by", "where", "coalesce", "null", "index",
        "aggregate", "having", "order by", "primary key", "transaction",
    ],
    "python": ["typing", "pydantic", "async", "exception", "validation", "test", "boundary"],
    "react": ["memo", "usecallback", "re-render", "state", "context", "profiler", "validation"],
    "non_coding": [
        "stakeholder", "priority", "metric", "risk", "trade-off", "tradeoff", "outcome",
        "feedback", "iteration", "scope", "timeline", "communication", "root cause", "alignment",
    ],
}


def _extract_signal_coverage(topic: str, answer: str, is_non_coding: bool = False) -> tuple[float, list[str], list[str]]:
    lower_ans = answer.lower()
    matched_signals: list[str] = []
    expected: list[str] = []

    for key, signals in TOPIC_RUBRIC_SIGNALS.items():
        if key == "non_coding":
            continue
        if key in topic.lower() or topic.lower() in key:
            expected = signals
            break
    if not expected:
        expected = (
            TOPIC_RUBRIC_SIGNALS["non_coding"]
            if is_non_coding
            else [
                "validation", "error", "edge", "timeout", "scale",
                "test", "boundary", "reliability", "latency", "exception",
            ]
        )

    for sig in expected:
        if sig in lower_ans:
            matched_signals.append(sig)

    words = re.findall(r"[a-zA-Z0-9_]+", answer)
    word_count = len(words)
    # Coverage out of 3 key signals gives strong conceptual foundation
    coverage_ratio = min(1.0, len(matched_signals) / 3.0)
    length_bonus = min(1.0, word_count / 30.0)
    verbal_score = (coverage_ratio * 0.65 + length_bonus * 0.35) * 100.0
    missing = [s for s in expected if s not in matched_signals][:4]
    return round(verbal_score, 1), matched_signals, missing


async def run_mad_hac_debate(
    req: InterviewEvaluateRequest,
    sandbox_result: SandboxResult,
) -> tuple[list[DebateRound], MetaSupervisorVerdict]:
    """
    Bounded Multi-Agent Debate & Hierarchical Actor-Critic (MAD-HAC) engine.
    - Max 2 debate rounds between Interviewer Agent & Skeptic Critic Agent.
    - Strong verbal explanation + passing sandbox + clean AST checks reliably score >= 85%.
    - Weak/hand-wavy answers or failing tests score < 65% and trigger remediation.
    """
    settings = get_settings()
    threshold = settings.readiness_threshold

    is_non_coding = (req.language or "").lower() == "non_coding"
    verbal_score, matched_signals, missing_signals = _extract_signal_coverage(
        req.skill_topic, req.candidate_answer, is_non_coding=is_non_coding
    )
    has_code = bool(req.code.strip()) and not is_non_coding

    if is_non_coding:
        code_score = 100.0
        raw_interviewer = verbal_score * 0.92 + (8.0 if len(matched_signals) >= 2 else 0.0)
        if len(req.candidate_answer.split()) >= 22 and len(matched_signals) >= 2:
            raw_interviewer = max(raw_interviewer, 90.0)
        interviewer_r1 = round(min(98.0, raw_interviewer), 1)
    else:
        if has_code:
            if sandbox_result.total_tests > 0:
                test_ratio = sandbox_result.passed_tests / sandbox_result.total_tests
            else:
                test_ratio = 1.0 if sandbox_result.passed else 0.0
            code_score = test_ratio * 65.0 + sandbox_result.ast_report.static_score * 0.35
        else:
            code_score = 35.0

        # Round 1: Interviewer Proposal
        raw_interviewer = verbal_score * 0.40 + code_score * 0.60 + 4.0
        if has_code and sandbox_result.passed and verbal_score >= 65.0:
            raw_interviewer = max(raw_interviewer, 89.0)
        interviewer_r1 = round(min(98.0, raw_interviewer), 1)

    if matched_signals:
        if is_non_coding:
            detail_phrase = "addressed scenario criteria thoroughly (non-coding track)"
        elif has_code:
            detail_phrase = f"passed {sandbox_result.passed_tests}/{sandbox_result.total_tests} sandbox tests"
        else:
            detail_phrase = "gave a conceptual overview"
        interviewer_claim_r1 = (
            f"Candidate explained key {req.skill_topic} concepts ({', '.join(matched_signals[:4])}) "
            f"and {detail_phrase}. Initial score: {interviewer_r1}%."
        )
    else:
        interviewer_claim_r1 = (
            f"Candidate attempted {req.skill_topic} with "
            f"{'sandbox code' if has_code else 'a brief verbal/scenario answer'}, scoring {interviewer_r1}% initially."
        )

    # Skeptic Critic Audit
    critic_flags: list[str] = []
    penalty = 0.0

    word_count = len(req.candidate_answer.split())
    if word_count < 16:
        critic_flags.append("Brief verbal answer (under 16 words) lacks depth.")
        penalty += 16.0 if not is_non_coding else 25.0
    if len(matched_signals) < 2:
        critic_flags.append(
            f"Missing domain specifics: expected concepts like {', '.join(missing_signals[:3])}."
        )
        penalty += 12.0 if not is_non_coding else 18.0

    if not is_non_coding:
        if not has_code:
            critic_flags.append("No executable code/commands submitted for verification.")
            penalty += 20.0
        else:
            ast_rep = sandbox_result.ast_report
            lang_lower = (req.language or "python").lower()
            if not ast_rep.syntax_valid:
                critic_flags.append("Syntax error — solution could not compile or parse.")
                penalty += 35.0
            if ast_rep.banned_constructs:
                critic_flags.append(f"Blocked unsafe constructs: {', '.join(ast_rep.banned_constructs)}.")
                penalty += 40.0
            if sandbox_result.total_tests > 0 and sandbox_result.passed_tests < sandbox_result.total_tests:
                critic_flags.append(
                    f"Failed {sandbox_result.total_tests - sandbox_result.passed_tests}/{sandbox_result.total_tests} runtime test cases."
                )
                penalty += 28.0
            if not ast_rep.has_error_handling:
                if lang_lower == "java":
                    critic_flags.append("Static check: missing explicit Java error handling (try/catch or throw).")
                elif lang_lower == "git":
                    critic_flags.append("Static check: missing safe inspection/sync step (git fetch / rebase / status).")
                elif lang_lower == "sql":
                    critic_flags.append("Static check: missing NULL-safety or deterministic ORDER BY clause.")
                else:
                    critic_flags.append("Static check: missing explicit error handling (try/except or raise).")
                penalty += 10.0
            if not ast_rep.has_edge_case_guards:
                critic_flags.append("Static check: missing boundary/workflow guard clauses.")
                penalty += 10.0

    critic_r1 = round(max(18.0, min(96.0, interviewer_r1 - penalty)), 1)
    if critic_flags:
        critic_challenge_r1 = (
            f"Flagged {len(critic_flags)} issue(s) against the {interviewer_r1}% proposal: "
            + " ".join(critic_flags[:2])
        )
    else:
        critic_challenge_r1 = (
            f"Audit verified: tests passed, error handling and edge guards are present. "
            f"Confirmed strong readiness at {critic_r1}%."
        )

    llm_debate = await llm_client.complete_json(
        system_prompt=(
            "You are simulating two technical reviewers: 1) AI Interviewer, 2) Strict Reviewer. "
            "Return JSON with keys: interviewer_claim, critic_challenge."
        ),
        user_prompt=(
            f"Skill: {req.skill_topic}. Question: {req.question}\n"
            f"Candidate answer: {req.candidate_answer}\n"
            f"Sandbox passed={sandbox_result.passed} ({sandbox_result.passed_tests}/{sandbox_result.total_tests}), "
            f"Critic flags={critic_flags}."
        ),
    )
    if llm_debate:
        if isinstance(llm_debate.get("interviewer_claim"), str):
            interviewer_claim_r1 = llm_debate["interviewer_claim"]
        if isinstance(llm_debate.get("critic_challenge"), str):
            critic_challenge_r1 = llm_debate["critic_challenge"]

    rounds = [
        DebateRound(
            round_number=1,
            interviewer_claim=interviewer_claim_r1,
            interviewer_score=interviewer_r1,
            critic_challenge=critic_challenge_r1,
            critic_flags=critic_flags,
            critic_score=critic_r1,
        )
    ]

    # Round 2 (Bounded max 2 rounds)
    gap = abs(interviewer_r1 - critic_r1)
    if gap > 6.0 or critic_flags:
        interviewer_r2 = round(interviewer_r1 * 0.45 + critic_r1 * 0.55, 1)
        critic_r2_adjust = 3.0 if (has_code and sandbox_result.passed and len(critic_flags) <= 1) else 0.0
        critic_r2 = round(min(96.0, critic_r1 + critic_r2_adjust), 1)

        if critic_flags:
            claim_r2 = (
                f"Acknowledging reviewer feedback ({critic_flags[0]}). "
                f"Adjusted score from {interviewer_r1}% to {interviewer_r2}%."
            )
            challenge_r2 = (
                f"Final alignment ({critic_r2}% vs {interviewer_r2}%): "
                + ("Tests passed so penalty stays bounded." if sandbox_result.passed else "Failing tests or missing guards require practice before sign-off.")
            )
        else:
            claim_r2 = f"Confirmed strong conceptual clarity and clean test execution ({interviewer_r2}%)."
            challenge_r2 = f"Agree with final score at {critic_r2}%."

        rounds.append(
            DebateRound(
                round_number=2,
                interviewer_claim=claim_r2,
                interviewer_score=interviewer_r2,
                critic_challenge=challenge_r2,
                critic_flags=critic_flags,
                critic_score=critic_r2,
            )
        )

    last_round = rounds[-1]
    consensus = round((last_round.interviewer_score * 0.45 + last_round.critic_score * 0.55), 1)

    if not is_non_coding and has_code and not sandbox_result.passed:
        consensus = min(consensus, 68.0)
    if not is_non_coding and not has_code:
        consensus = min(consensus, 70.0)

    if consensus >= threshold:
        verdict = MetaSupervisorVerdict(
            consensus_score=consensus,
            decision="PASS",
            remediation_triggered=False,
            remediation_skill=None,
            rationale=(
                f"Cleared {req.skill_topic} at {consensus}% (>= {threshold}% target) "
                + ("with thorough scenario and conceptual reasoning." if is_non_coding else "with verified sandbox tests and static checks.")
            ),
            next_step="View your updated Readiness Report.",
        )
    else:
        verdict = MetaSupervisorVerdict(
            consensus_score=consensus,
            decision="REMEDIATE",
            remediation_triggered=True,
            remediation_skill=req.skill_topic,
            rationale=(
                f"Score {consensus}% is below the {threshold}% clearance target. "
                + (f"Main gaps: {'; '.join(critic_flags[:2])}" if critic_flags else "Needs deeper explanation and edge-case handling.")
            ),
            next_step=f"Review the 5-minute Study Guide for {req.skill_topic} and try again.",
        )

    return rounds, verdict
