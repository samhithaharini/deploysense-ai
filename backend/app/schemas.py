from datetime import datetime, timezone
from typing import Literal, Optional
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Step 1: Account Digital Twin Schemas
# ---------------------------------------------------------------------------
class SkillRubricItem(BaseModel):
    skill: str
    weight: float = Field(ge=0.0, le=1.0)
    category: str = "Core Engineering"
    target_proficiency: int = Field(default=80, ge=0, le=100)
    critical: bool = True
    keywords: list[str] = Field(default_factory=list)


class SkillGraphEdge(BaseModel):
    source: str
    target: str
    relationship: str = "supports"


class AccountIngestRequest(BaseModel):
    account_id: Optional[str] = None
    account_name: str = Field(..., min_length=2)
    industry: str = "Enterprise Technology"
    tech_stack: list[str] = Field(default_factory=list)
    jd_requirements: list[str] = Field(default_factory=list)


class AccountTwin(BaseModel):
    account_id: str
    owner_user_id: str = ""
    account_name: str
    industry: str
    tech_stack: list[str]
    jd_requirements: list[str]
    skill_rubric: list[SkillRubricItem]
    graph_edges: list[SkillGraphEdge]
    verification_notes: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Step 2: Associate Delta Profiler & User Profile Schemas
# ---------------------------------------------------------------------------
class SkillGap(BaseModel):
    skill: str
    category: str
    required_level: int
    current_level: int
    gap_score: int
    weight: float
    priority: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    reason: str
    recommended_action: str


class AssociateProfileRequest(BaseModel):
    associate_id: Optional[str] = None
    name: str = Field(..., min_length=2)
    role: str = "Software Engineer"
    experience_years: float = 3.0
    account_id: str
    current_skills: dict[str, int] = Field(default_factory=dict)
    resume_summary: str = ""
    git_commit_summary: list[str] = Field(default_factory=list)


class AssociateDeltaProfile(BaseModel):
    associate_id: str
    name: str
    role: str
    experience_years: float
    account_id: str
    current_skills: dict[str, int]
    resume_summary: str
    git_commit_summary: list[str]
    overall_match_score: float
    vector_similarity: float
    gaps: list[SkillGap]
    top_gap_headline: str
    verification_notes: list[str] = Field(default_factory=list)
    updated_at: str = Field(default_factory=utc_now_iso)


class UserProfileUpdateRequest(BaseModel):
    name: str = Field(..., min_length=2)
    role: str = Field(default="Software Engineer", min_length=2)
    experience_years: float = Field(default=2.0, ge=0.0, le=50.0)
    skills: dict[str, int] = Field(default_factory=dict)
    resume_summary: str = ""
    account_id: Optional[str] = None


class SkillVerificationItem(BaseModel):
    verification_id: str
    associate_id: str
    manager_id: str
    manager_name: str
    skill_name: str
    verified_level: int
    status: Literal["Verified", "Rejected"] = "Verified"
    notes: str = ""
    verified_at: str


class VerifySkillRequest(BaseModel):
    skill_name: str = Field(..., min_length=1)
    verified_level: Optional[int] = Field(default=None, ge=0, le=100)
    approved: bool = True
    notes: str = ""


class ManagerAddEmployeeRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    job_role: str = "Software Engineer"
    experience_years: float = 2.0
    skills: dict[str, int] = Field(default_factory=dict)


class ManagerAssignEmployeeRequest(BaseModel):
    user_id: str = Field(..., min_length=1)


class UserProfileResponse(BaseModel):
    user_id: str
    associate_id: str
    name: str
    username: str
    email: str
    user_role: str
    job_role: str
    experience_years: float
    skills: dict[str, int]
    resume_summary: str
    account_id: str
    overall_match_score: float
    acps_score: float
    manager_id: Optional[str] = None
    manager_name: Optional[str] = None
    manager_email: Optional[str] = None
    manager_username: Optional[str] = None
    verified_skills: list[SkillVerificationItem] = Field(default_factory=list)
    updated_at: str


# ---------------------------------------------------------------------------
# Step 3: Adaptive ELAI Micro-Prep Schemas
# ---------------------------------------------------------------------------
class Flashcard(BaseModel):
    id: str
    front: str
    back: str
    difficulty: Literal["Core", "Deep Dive", "Edge Case"] = "Core"


class ConceptBlock(BaseModel):
    title: str
    explanation: str
    code_example: str = ""


AssessmentLanguage = Literal["python", "javascript", "java", "git", "sql", "non_coding"]


class CodingKata(BaseModel):
    title: str
    language: AssessmentLanguage = "python"
    prompt: str
    starter_code: str
    sample_strong_answer: str = ""
    sample_strong_code: str = ""
    sample_weak_answer: str = ""
    sample_weak_code: str = ""
    test_cases: list[str] = Field(default_factory=list)
    expected_concepts: list[str] = Field(default_factory=list)
    interview_question: str


class ElaiPrepRequest(BaseModel):
    associate_id: str
    account_id: str
    target_skill: Optional[str] = None
    focus_module: Optional[str] = None


class ElaiCapsule(BaseModel):
    capsule_id: str
    associate_id: str
    account_id: str
    target_skill: str
    focus_module: Optional[str] = None
    user_level_score: int = 0
    user_level_label: Literal["Introduction", "Beginner", "Intermediate", "Advanced"] = "Introduction"
    target_level_score: int = 80
    generation_source: str = "local"
    estimated_minutes: int = 5
    concepts: list[ConceptBlock] = Field(default_factory=list)
    summary_notes: str
    key_pitfalls: list[str]
    flashcards: list[Flashcard]
    coding_kata: CodingKata
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Step 4: MAD-HAC Debate, Proctoring & AST Sandbox Schemas
# ---------------------------------------------------------------------------
class ProctoringReport(BaseModel):
    enabled: bool = False
    camera_active: bool = False
    tab_switches: int = 0
    paste_events: int = 0
    face_alerts: int = 0
    device_alerts: int = 0
    duration_seconds: int = 0
    integrity_score: float = 100.0
    notes: list[str] = Field(default_factory=list)


class ProctorFrameRequest(BaseModel):
    image_base64: str


class ProctorFrameResponse(BaseModel):
    proctor_engine: str
    person_count: int = 1
    multiple_people_detected: bool = False
    no_person_detected: bool = False
    phone_detected: bool = False
    earbuds_or_airpods_detected: bool = False
    camera_covered: bool = False
    violations: list[str] = Field(default_factory=list)
    integrity_penalty: int = 0
    status: Literal["CLEAR", "WARNING", "VIOLATION"] = "CLEAR"


class ASTReport(BaseModel):
    language: str
    syntax_valid: bool
    function_count: int = 0
    function_names: list[str] = Field(default_factory=list)
    cyclomatic_complexity: int = 1
    has_error_handling: bool = False
    has_edge_case_guards: bool = False
    banned_constructs: list[str] = Field(default_factory=list)
    quality_notes: list[str] = Field(default_factory=list)
    static_score: float = 0.0


class SandboxResult(BaseModel):
    executed: bool
    passed: bool
    passed_tests: int = 0
    total_tests: int = 0
    stdout: str = ""
    stderr: str = ""
    runtime_ms: int = 0
    ast_report: ASTReport


class SandboxRunRequest(BaseModel):
    language: AssessmentLanguage = "python"
    code: str
    test_cases: list[str] = Field(default_factory=list)


class DebateRound(BaseModel):
    round_number: int
    interviewer_claim: str
    interviewer_score: float
    critic_challenge: str
    critic_flags: list[str] = Field(default_factory=list)
    critic_score: float


class MetaSupervisorVerdict(BaseModel):
    consensus_score: float
    decision: Literal["PASS", "REMEDIATE"]
    remediation_triggered: bool
    remediation_skill: Optional[str] = None
    rationale: str
    next_step: str


class BKTUpdate(BaseModel):
    skill: str
    prior_p_known: float
    posterior_p_known: float
    observation_correct: bool
    acps_score: float


class InterviewEvaluateRequest(BaseModel):
    associate_id: str
    account_id: str
    skill_topic: str
    question: str
    candidate_answer: str
    code: str = ""
    language: AssessmentLanguage = "python"
    test_cases: list[str] = Field(default_factory=list)
    proctoring: Optional[ProctoringReport] = None
    schedule_day: Optional[int] = None


class InterviewEvaluationResponse(BaseModel):
    evaluation_id: str
    associate_id: str
    account_id: str
    skill_topic: str
    sandbox_result: SandboxResult
    debate_rounds: list[DebateRound]
    meta_supervisor: MetaSupervisorVerdict
    bkt_update: BKTUpdate
    proctoring: ProctoringReport = Field(default_factory=ProctoringReport)
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Step 5: Readiness Gatekeeper & Dashboard Schemas
# ---------------------------------------------------------------------------
class BKTPoint(BaseModel):
    step: int
    skill: str
    p_known: float
    acps_score: float
    consensus_score: float
    timestamp: str


class SkillHeatmapItem(BaseModel):
    skill: str
    weight: float
    target_level: int
    current_level: int
    bkt_mastery: float
    status: Literal["Ready", "Borderline", "Gap"]


class EvaluationSummary(BaseModel):
    evaluation_id: str
    skill_topic: str
    language: str = "python"
    consensus_score: float
    decision: Literal["PASS", "REMEDIATE"]
    code_passed: bool
    proctored: bool = False
    integrity_score: float = 100.0
    created_at: str


class ReadinessDashboardResponse(BaseModel):
    associate_id: str
    associate_name: str
    role: str
    account_id: str
    account_name: str
    acps_score: float
    readiness_status: Literal["Ready for Client", "Needs Remediation"]
    threshold: float
    deployment_approved: bool
    recommendation: str
    skill_heatmap: list[SkillHeatmapItem]
    bkt_history: list[BKTPoint]
    recent_evaluations: list[EvaluationSummary]
    schedule_completed_days: int = 0
    schedule_total_days: int = 0
    booked_slot_summary: Optional[str] = None
    manager_id: Optional[str] = None
    manager_name: Optional[str] = None
    manager_email: Optional[str] = None
    manager_username: Optional[str] = None
    verified_skills: list[SkillVerificationItem] = Field(default_factory=list)
    current_skills: dict[str, int] = Field(default_factory=dict)
    last_updated_at: str = ""


class DeployDecisionRequest(BaseModel):
    approved: bool = True
    notes: str = ""


# ---------------------------------------------------------------------------
# 20-Day Study Schedule, Slot Booking & Notifications
# ---------------------------------------------------------------------------
class CourseModule(BaseModel):
    title: str
    duration_minutes: int
    objective: str


class StudyDayItem(BaseModel):
    day_number: int
    date: str
    weekday: str
    skill_topic: str
    level_tier: str
    course_title: str
    modules: list[CourseModule]
    daily_minutes: int
    reading_completed: bool = False
    assessment_completed: bool = False
    assessment_score: Optional[float] = None
    status: Literal["completed", "today", "upcoming"] = "upcoming"


class ScheduleGenerateRequest(BaseModel):
    account_id: str
    days: int = Field(default=20, ge=1, le=90)
    daily_minutes: int = Field(default=60, ge=15, le=300)
    target_interview_date: Optional[str] = None


class StudyScheduleResponse(BaseModel):
    associate_id: str
    account_id: str
    account_name: str
    start_date: str
    target_interview_date: str
    days_remaining: int
    daily_minutes: int
    completed_days: int
    total_days: int
    today_day_number: int
    plan: list[StudyDayItem]
    updated_at: str


class SlotBookRequest(BaseModel):
    account_id: str
    slot_date: str
    slot_time: str
    panel_type: str = "Internal Technical Panel"


class InterviewSlot(BaseModel):
    slot_id: str
    associate_id: str
    account_id: str
    slot_date: str
    slot_time: str
    panel_type: str
    status: Literal["BOOKED", "COMPLETED", "CANCELLED"] = "BOOKED"
    can_launch: bool = False
    time_left_label: str = ""
    created_at: str = Field(default_factory=utc_now_iso)


class NotificationItem(BaseModel):
    notif_id: str
    category: Literal["today_plan", "assessment", "score", "slot", "verification"]
    title: str
    message: str
    action_tab: str = ""
    action_skill: str = ""
    is_read: bool = False
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Authenticated 5-10 Skill MCQ Quiz Schemas
# ---------------------------------------------------------------------------
class MCQGenerateRequest(BaseModel):
    associate_id: str
    account_id: str
    skill_topic: str
    num_questions: int = Field(default=6, ge=5, le=10)


class MCQQuestionPublic(BaseModel):
    question_id: str
    question: str
    options: list[str]
    difficulty: str = "Core"
    concept_tag: str = ""


class MCQQuizResponse(BaseModel):
    quiz_id: str
    associate_id: str
    account_id: str
    skill_topic: str
    level_label: str
    questions: list[MCQQuestionPublic]


class MCQSubmitRequest(BaseModel):
    quiz_id: str
    answers: dict[str, int]
    proctoring: Optional[ProctoringReport] = None
    schedule_day: Optional[int] = None


class MCQQuestionResult(BaseModel):
    question_id: str
    question: str
    options: list[str]
    chosen_index: Optional[int] = None
    correct_index: int
    is_correct: bool
    explanation: str


class MCQSubmitResponse(BaseModel):
    quiz_id: str
    skill_topic: str
    correct_count: int
    total_questions: int
    score_percent: float
    decision: Literal["PASS", "REMEDIATE"]
    bkt_update: BKTUpdate
    results: list[MCQQuestionResult]
