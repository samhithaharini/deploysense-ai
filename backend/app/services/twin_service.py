import re
import uuid

from app.schemas import (
    AccountIngestRequest,
    AccountTwin,
    AssociateDeltaProfile,
    AssociateProfileRequest,
    SkillGap,
    SkillGraphEdge,
    SkillRubricItem,
)
from app.store import cosine_text_similarity, store


SKILL_CATALOG: dict[str, dict] = {
    "Spring Security JWT": {
        "category": "Security & Auth",
        "target_proficiency": 85,
        "critical": True,
        "keywords": ["jwt", "oauth2", "spring security", "token", "rbac", "filter", "claims", "rotation"],
    },
    "Async Concurrency": {
        "category": "Distributed Systems & Performance",
        "target_proficiency": 85,
        "critical": True,
        "keywords": ["async", "asyncio", "completablefuture", "threadpool", "race", "lock", "semaphore", "concurrency"],
    },
    "Spring Boot": {
        "category": "Backend Frameworks",
        "target_proficiency": 80,
        "critical": True,
        "keywords": ["spring", "boot", "rest", "jpa", "actuator", "microservice", "di"],
    },
    "React": {
        "category": "Frontend Engineering",
        "target_proficiency": 80,
        "critical": False,
        "keywords": ["react", "hooks", "memo", "state", "vite", "typescript", "rendering"],
    },
    "Python": {
        "category": "Backend & AI Engineering",
        "target_proficiency": 80,
        "critical": True,
        "keywords": ["python", "fastapi", "pydantic", "async", "pytest", "typing"],
    },
    "Kafka Event Streaming": {
        "category": "Messaging & Resilience",
        "target_proficiency": 80,
        "critical": True,
        "keywords": ["kafka", "idempotency", "dlq", "offset", "consumer", "partition", "event"],
    },
    "AWS Cloud & Containers": {
        "category": "Cloud & DevOps",
        "target_proficiency": 75,
        "critical": False,
        "keywords": ["aws", "ecs", "eks", "docker", "iam", "s3", "cloudwatch"],
    },
}


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or f"id-{uuid.uuid4().hex[:6]}"


def _infer_skills_from_request(req: AccountIngestRequest) -> list[str]:
    candidates: list[str] = []
    seen = set()

    def add_skill(name: str) -> None:
        key = name.strip()
        if key and key.lower() not in seen:
            seen.add(key.lower())
            candidates.append(key)

    for tech in req.tech_stack:
        add_skill(tech)

    jd_blob = " ".join(req.jd_requirements).lower()
    if any(k in jd_blob for k in ["jwt", "oauth", "security", "rbac", "auth"]):
        add_skill("Spring Security JWT")
    if any(k in jd_blob for k in ["async", "concurren", "thread", "parallel", "non-blocking", "rate limit"]):
        add_skill("Async Concurrency")
    if any(k in jd_blob for k in ["kafka", "idempoten", "event", "dlq", "messaging"]):
        add_skill("Kafka Event Streaming")
    if any(k in jd_blob for k in ["aws", "eks", "docker", "cloud", "kubernetes"]):
        add_skill("AWS Cloud & Containers")

    if not candidates:
        raise ValueError("Please provide at least one required skill or Job Description requirement.")
    return candidates


def ingest_account_twin(req: AccountIngestRequest, owner_user_id: str = "") -> AccountTwin:
    account_id = req.account_id or f"acc-{_slugify(req.account_name)}-{uuid.uuid4().hex[:4]}"
    skills = _infer_skills_from_request(req)
    jd_blob = " ".join(req.jd_requirements).lower()

    raw_weights: list[tuple[str, float, dict]] = []
    for skill in skills:
        meta = SKILL_CATALOG.get(
            skill,
            {
                "category": "Account Specialty",
                "target_proficiency": 80,
                "critical": True,
                "keywords": [w.lower() for w in skill.split() if len(w) > 2],
            },
        )
        mentions = sum(1 for kw in meta["keywords"] if kw in jd_blob)
        base_weight = 1.4 if meta["critical"] else 1.0
        raw_weights.append((skill, base_weight + min(mentions * 0.25, 1.0), meta))

    total_w = sum(w for _, w, _ in raw_weights) or 1.0
    rubric: list[SkillRubricItem] = []
    for skill, w, meta in raw_weights:
        rubric.append(
            SkillRubricItem(
                skill=skill,
                weight=round(w / total_w, 4),
                category=meta["category"],
                target_proficiency=meta["target_proficiency"],
                critical=meta["critical"],
                keywords=meta["keywords"],
            )
        )

    rubric.sort(key=lambda r: r.weight, reverse=True)

    skill_names = [r.skill for r in rubric]
    edges: list[SkillGraphEdge] = []
    preferred_links = [
        ("Spring Boot", "Spring Security JWT", "secures"),
        ("Spring Boot", "Async Concurrency", "scales"),
        ("Python", "Async Concurrency", "executes"),
        ("Kafka Event Streaming", "Async Concurrency", "backpressures"),
        ("Spring Security JWT", "React", "authenticates"),
        ("AWS Cloud & Containers", "Spring Boot", "hosts"),
    ]
    for src, tgt, rel in preferred_links:
        if src in skill_names and tgt in skill_names:
            edges.append(SkillGraphEdge(source=src, target=tgt, relationship=rel))
    if not edges and len(skill_names) > 1:
        for idx in range(len(skill_names) - 1):
            edges.append(
                SkillGraphEdge(
                    source=skill_names[0],
                    target=skill_names[idx + 1],
                    relationship="requires",
                )
            )

    twin = AccountTwin(
        account_id=account_id,
        owner_user_id=owner_user_id,
        account_name=req.account_name,
        industry=req.industry,
        tech_stack=req.tech_stack,
        jd_requirements=req.jd_requirements,
        skill_rubric=rubric,
        graph_edges=edges,
    )
    store.save_account(twin)
    return twin


def profile_associate_delta(req: AssociateProfileRequest) -> AssociateDeltaProfile:
    associate_id = req.associate_id or f"assoc-{_slugify(req.name)}-{uuid.uuid4().hex[:4]}"
    account = store.get_account(req.account_id) if req.account_id else None

    if req.account_id and not account:
        raise ValueError(f"Account '{req.account_id}' not found. Add a Job Description first.")

    # No JD added yet: store user's skills/resume cleanly without inventing gaps
    if not account:
        profile = AssociateDeltaProfile(
            associate_id=associate_id,
            name=req.name,
            role=req.role,
            experience_years=req.experience_years,
            account_id="",
            current_skills=req.current_skills,
            resume_summary=req.resume_summary,
            git_commit_summary=req.git_commit_summary,
            overall_match_score=0.0,
            vector_similarity=0.0,
            gaps=[],
            top_gap_headline="Add a Job Description to compute your skill match.",
        )
        store.save_associate(profile)
        return profile

    git_blob = " ".join(req.git_commit_summary).lower()
    resume_blob = req.resume_summary.lower()
    evidence_blob = f"{resume_blob} {git_blob}"

    account_doc = " ".join(account.tech_stack + account.jd_requirements)
    associate_doc = " ".join(
        list(req.current_skills.keys()) + [req.resume_summary] + req.git_commit_summary
    )
    vector_sim = cosine_text_similarity(account_doc, associate_doc)

    # If user hasn't provided ANY skills or resume yet, don't fabricate fake baseline numbers
    has_user_input = bool(req.current_skills) or bool(req.resume_summary.strip()) or bool(req.git_commit_summary)

    gaps: list[SkillGap] = []
    weighted_attainment = 0.0
    total_weight = sum(item.weight for item in account.skill_rubric) or 1.0
    normalized_skills = {k.lower(): v for k, v in req.current_skills.items()}

    if has_user_input:
        for item in account.skill_rubric:
            current = normalized_skills.get(item.skill.lower())
            if current is None:
                for sk, val in normalized_skills.items():
                    if sk in item.skill.lower() or item.skill.lower() in sk:
                        current = val
                        break
            if current is None:
                hits = sum(1 for kw in item.keywords if kw in evidence_blob)
                current = min(65, hits * 15) if hits > 0 else 0
            else:
                git_hits = sum(1 for kw in item.keywords if kw in git_blob)
                if git_hits > 0:
                    current = min(100, current + min(git_hits * 3, 6))

            attainment = min(1.0, current / max(item.target_proficiency, 1))
            weighted_attainment += attainment * item.weight

            delta = max(0, item.target_proficiency - current)
            weighted_impact = delta * item.weight

            if delta >= 35 or (item.critical and delta >= 25):
                priority = "CRITICAL"
            elif delta >= 20 or weighted_impact >= 4.0:
                priority = "HIGH"
            elif delta >= 10:
                priority = "MEDIUM"
            else:
                priority = "LOW"

            if delta > 0:
                reason = f"Target {item.target_proficiency}% vs current {current}% (weight {int(item.weight * 100)}%)."
                action = f"Study the 5-min guide & complete practice interview on {item.skill}."
            else:
                reason = f"Meets or exceeds target proficiency ({current}% vs {item.target_proficiency}%)."
                action = "Maintain readiness."

            gaps.append(
                SkillGap(
                    skill=item.skill,
                    category=item.category,
                    required_level=item.target_proficiency,
                    current_level=current,
                    gap_score=delta,
                    weight=item.weight,
                    priority=priority,
                    reason=reason,
                    recommended_action=action,
                )
            )

        priority_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        gaps.sort(key=lambda g: (priority_rank[g.priority], -(g.gap_score * g.weight)))
        overall_match = round((weighted_attainment / total_weight) * 100, 1)
        top_gaps = [g.skill for g in gaps if g.gap_score >= 15][:2]
        headline = (
            f"Needs Practice: {' & '.join(top_gaps)}"
            if top_gaps
            else "Strong baseline match across all job skills"
        )
    else:
        overall_match = 0.0
        headline = "Upload your resume or add your skills to compare against this JD."

    profile = AssociateDeltaProfile(
        associate_id=associate_id,
        name=req.name,
        role=req.role,
        experience_years=req.experience_years,
        account_id=req.account_id,
        current_skills=req.current_skills,
        resume_summary=req.resume_summary,
        git_commit_summary=req.git_commit_summary,
        overall_match_score=overall_match,
        vector_similarity=vector_sim,
        gaps=gaps,
        top_gap_headline=headline,
    )
    store.save_associate(profile)
    return profile
