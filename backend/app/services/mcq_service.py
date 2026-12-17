import uuid
from dataclasses import dataclass

from app.config import get_settings
from app.schemas import (
    ASTReport,
    DebateRound,
    InterviewEvaluationResponse,
    MCQGenerateRequest,
    MCQQuestionPublic,
    MCQQuestionResult,
    MCQQuizResponse,
    MCQSubmitRequest,
    MCQSubmitResponse,
    MetaSupervisorVerdict,
    ProctoringReport,
    SandboxResult,
)
from app.services.bkt import update_bkt_after_evaluation
from app.services.elai_service import _resolve_user_skill_level
from app.services.llm_client import llm_client
from app.store import store


@dataclass
class _StoredMCQItem:
    question_id: str
    question: str
    options: list[str]
    correct_index: int
    explanation: str
    difficulty: str
    concept_tag: str


@dataclass
class _StoredQuiz:
    quiz_id: str
    owner_user_id: str
    associate_id: str
    account_id: str
    skill_topic: str
    level_label: str
    items: list[_StoredMCQItem]
    submitted: bool = False


_ACTIVE_QUIZZES: dict[str, _StoredQuiz] = {}


MCQ_BANK: dict[str, list[dict]] = {
    "Python": [
        {
            "question": "Why should mutable objects like `[]` or `{}` never be used as default function parameter values in Python?",
            "options": [
                "They cause a SyntaxError in Python 3.11+",
                "They are created once at function definition time and shared across calls",
                "They cannot be passed to async functions",
                "They automatically convert to tuples at runtime",
            ],
            "correct_index": 1,
            "explanation": "Default arguments are evaluated once when `def` executes; mutating a default list persists across future invocations.",
            "difficulty": "Core",
            "concept_tag": "Functions & Scoping",
        },
        {
            "question": "Which data structure provides O(1) average lookup and preserves insertion order for building an LRU cache?",
            "options": ["list", "set", "collections.OrderedDict", "heapq"],
            "correct_index": 2,
            "explanation": "OrderedDict supports O(1) `move_to_end()` and `popitem(last=False)` for O(1) LRU eviction.",
            "difficulty": "Deep Dive",
            "concept_tag": "Data Structures",
        },
        {
            "question": "What does Python's Global Interpreter Lock (GIL) NOT protect automatically?",
            "options": [
                "Reference counting inside CPython",
                "Single-bytecode list.append() calls",
                "Compound check-then-act operations across threads",
                "Memory allocation inside CPython",
            ],
            "correct_index": 2,
            "explanation": "Threads can interleave between reading a value and writing back, requiring explicit locks for compound state transitions.",
            "difficulty": "Deep Dive",
            "concept_tag": "Concurrency",
        },
        {
            "question": "When streaming a 10 GB log file in Python, what is the most memory-safe approach?",
            "options": [
                "Load all lines with `file.readlines()`",
                "Iterate lazily with a generator (`yield`)",
                "Copy the file into a global list first",
                "Sort the entire file in memory before filtering",
            ],
            "correct_index": 1,
            "explanation": "Generators yield one record at a time without holding the entire file in RAM.",
            "difficulty": "Core",
            "concept_tag": "Memory Efficiency",
        },
        {
            "question": "Why is catching bare `except:` considered an anti-pattern in production Python?",
            "options": [
                "It slows down loops by 10x",
                "It catches `SystemExit` and `KeyboardInterrupt` and hides unexpected bugs",
                "It disables type checking in FastAPI",
                "It prevents `finally` blocks from running",
            ],
            "correct_index": 1,
            "explanation": "Always catch explicit exception classes like `(ValueError, TypeError)` instead of bare `except:`.",
            "difficulty": "Core",
            "concept_tag": "Error Handling",
        },
        {
            "question": "What is the purpose of `functools.wraps(fn)` inside a Python decorator?",
            "options": [
                "To make synchronous functions run asynchronously",
                "To preserve the original function's `__name__`, `__doc__`, and metadata",
                "To cache function return values automatically",
                "To bypass Python's recursion limit",
            ],
            "correct_index": 1,
            "explanation": "`@wraps` copies metadata onto the wrapper so introspection, logging, and frameworks see the real function.",
            "difficulty": "Core",
            "concept_tag": "Decorators",
        },
        {
            "question": "In `asyncio`, how do you prevent `asyncio.gather()` from exhausting a downstream DB connection pool?",
            "options": [
                "Wrap worker calls with `asyncio.Semaphore(max_concurrency)`",
                "Use `time.sleep()` inside async coroutines",
                "Create a new event loop per item",
                "Remove all `await` keywords",
            ],
            "correct_index": 0,
            "explanation": "An `asyncio.Semaphore` bounds simultaneous in-flight tasks; `time.sleep()` would block the entire event loop.",
            "difficulty": "Edge Case",
            "concept_tag": "Async Concurrency",
        },
        {
            "question": "Which check safely handles missing keys when parsing an untrusted JSON dict?",
            "options": [
                "Direct indexing `payload['user']['id']` without checks",
                "Checking `isinstance(payload, dict)` and using `.get()` with explicit validation",
                "Converting the dict to a string and using regex",
                "Using `eval()` on the payload",
            ],
            "correct_index": 1,
            "explanation": "Checking types with `isinstance` and reading safely via `.get()` avoids `KeyError` and `AttributeError`.",
            "difficulty": "Core",
            "concept_tag": "Input Validation",
        },
        {
            "question": "How do you validate that a numeric limit parameter is strictly positive?",
            "options": [
                "Silently set negative values to 9999",
                "Guard early with `if limit < 1: raise ValueError(...)`",
                "Ignore it until an OutOfMemoryError occurs",
                "Wrap it in `str(limit)`",
            ],
            "correct_index": 1,
            "explanation": "Fail fast at function boundaries with an explicit `ValueError`.",
            "difficulty": "Core",
            "concept_tag": "Boundary Checks",
        },
        {
            "question": "What happens in `asyncio.gather(t1, t2)` by default if `t1` raises an exception?",
            "options": [
                "`gather` immediately propagates `t1`'s exception to the caller",
                "`gather` silently returns `None` for all tasks",
                "`t1` is automatically retried 3 times",
                "Python exits the process immediately",
            ],
            "correct_index": 0,
            "explanation": "Unless `return_exceptions=True` is passed or per-task `try/except` is used, the first exception cancels/raises immediately.",
            "difficulty": "Edge Case",
            "concept_tag": "Async Error Isolation",
        },
    ],
    "React": [
        {
            "question": "Why should you never mutate a React state array directly using `.push()`?",
            "options": [
                "Arrays in React are read-only frozen objects",
                "Mutating keeps the same object reference, so React may skip re-rendering",
                "`.push()` triggers an infinite render loop",
                "JSX cannot render arrays created with `.push()`",
            ],
            "correct_index": 1,
            "explanation": "React uses `Object.is` reference comparison; always return a new array copy (`[...prev, item]`).",
            "difficulty": "Core",
            "concept_tag": "Immutability",
        },
        {
            "question": "Why is using the array `index` as a React `key` discouraged for lists that reorder or delete items?",
            "options": [
                "It causes syntax errors in Vite",
                "Shifting indices cause React to reuse DOM/state from the wrong item",
                "React only supports string keys, not numbers",
                "Keys are required to be globally unique across the entire app",
            ],
            "correct_index": 1,
            "explanation": "Use a stable unique ID (like `item.id`) so React reconciles component instances accurately.",
            "difficulty": "Core",
            "concept_tag": "Reconciliation",
        },
        {
            "question": "How do you prevent stale out-of-order network responses when fetching inside `useEffect`?",
            "options": [
                "Use an `AbortController` or cancellation flag inside the `useEffect` cleanup function",
                "Disable React StrictMode",
                "Call `fetch()` directly inside `useState()`",
                "Remove the dependency array completely",
            ],
            "correct_index": 0,
            "explanation": "Cleanup aborts in-flight requests or ignores outdated responses before setting state.",
            "difficulty": "Deep Dive",
            "concept_tag": "Hooks & Async",
        },
        {
            "question": "When should you use functional updates `setCount(c => c + 1)`?",
            "options": [
                "Only when rendering lists",
                "Whenever the next state depends on the previous state, avoiding stale closures",
                "Only inside class components",
                "When resetting state to `null`",
            ],
            "correct_index": 1,
            "explanation": "Functional updates always receive the latest queued state value.",
            "difficulty": "Core",
            "concept_tag": "State Batching",
        },
        {
            "question": "Why can `<MyContext.Provider value={{ user, setUser }}>` cause extra re-renders?",
            "options": [
                "Context only accepts primitive strings",
                "A fresh object literal is created every parent render, failing reference equality for consumers",
                "Providers cannot wrap more than 3 children",
                "`useContext` ignores `value` updates",
            ],
            "correct_index": 1,
            "explanation": "Memoize context values with `useMemo` or split state/dispatch contexts.",
            "difficulty": "Deep Dive",
            "concept_tag": "Context Performance",
        },
        {
            "question": "What is the cleanest way to handle derived data like `filteredItems` in React?",
            "options": [
                "Store `filteredItems` in a second `useState` and sync it with `useEffect`",
                "Compute `filteredItems` directly during render (or via `useMemo` if expensive)",
                "Store it in `localStorage` on every keystroke",
                "Mutate `props.items` directly",
            ],
            "correct_index": 1,
            "explanation": "Computing derived values during render avoids out-of-sync state and extra render cycles.",
            "difficulty": "Core",
            "concept_tag": "Derived State",
        },
        {
            "question": "How do you safely recover if an optimistic UI update fails on the server?",
            "options": [
                "Reload the entire browser tab automatically",
                "Capture the previous immutable snapshot before updating and roll back in `catch`",
                "Leave the optimistic item in state silently",
                "Disable error handling",
            ],
            "correct_index": 1,
            "explanation": "Keeping the prior snapshot allows instant rollback on API failure.",
            "difficulty": "Edge Case",
            "concept_tag": "Optimistic UI",
        },
    ],
    "Spring Security JWT": [
        {
            "question": "Where should stateless JWT validation run in Spring Security?",
            "options": [
                "Inside a custom `OncePerRequestFilter` before `UsernamePasswordAuthenticationFilter`",
                "Inside a JPA `@Entity` constructor",
                "Inside the frontend `localStorage` getter",
                "After the controller returns its HTTP response",
            ],
            "correct_index": 0,
            "explanation": "Registering the JWT filter before `UsernamePasswordAuthenticationFilter` populates `SecurityContextHolder` per request.",
            "difficulty": "Core",
            "concept_tag": "FilterChain",
        },
        {
            "question": "Why must a JWT verifier pin an explicit signing algorithm allowlist (e.g. RS256)?",
            "options": [
                "To compress the JSON payload size",
                "To prevent `alg=none` or RS256-to-HS256 key-confusion attacks",
                "To allow unsigned tokens in development",
                "To store passwords inside the JWT header",
            ],
            "correct_index": 1,
            "explanation": "Without algorithm pinning, attackers can forge tokens using `alg=none` or signing HS256 with a known public key.",
            "difficulty": "Edge Case",
            "concept_tag": "Crypto Hardening",
        },
        {
            "question": "How do you revoke a compromised stateless JWT immediately before its `exp` time?",
            "options": [
                "Restart every microservice container",
                "Use short access TTLs paired with a Redis `jti` denylist",
                "Ask the user to clear their browser cache",
                "Change the JSON field names",
            ],
            "correct_index": 1,
            "explanation": "Storing the token's unique `jti` in Redis until its short expiry enables instant revocation.",
            "difficulty": "Deep Dive",
            "concept_tag": "Revocation",
        },
        {
            "question": "Which `SessionCreationPolicy` is required for pure stateless JWT microservices?",
            "options": ["ALWAYS", "IF_REQUIRED", "STATELESS", "NEVER_USE_FILTERS"],
            "correct_index": 2,
            "explanation": "`SessionCreationPolicy.STATELESS` prevents Spring Security from creating HTTP sessions.",
            "difficulty": "Core",
            "concept_tag": "Stateless Config",
        },
        {
            "question": "Which claims should ALWAYS be validated before trusting a JWT payload?",
            "options": [
                "Only `sub`",
                "Signature, `iss` (issuer), `exp` (expiry > now), `sub`, and RBAC `roles`",
                "Only the token length",
                "Only the HTTP `User-Agent` header",
            ],
            "correct_index": 1,
            "explanation": "Validating signature, issuer, expiration boundary, and roles prevents forged or expired access.",
            "difficulty": "Core",
            "concept_tag": "Claims Validation",
        },
        {
            "question": "What HTTP status code should be returned when an authenticated user lacks the required RBAC role?",
            "options": ["200 OK", "401 Unauthorized", "403 Forbidden", "404 Not Found"],
            "correct_index": 2,
            "explanation": "401 means unauthenticated; 403 Forbidden means authenticated but lacking authorization.",
            "difficulty": "Core",
            "concept_tag": "RBAC",
        },
    ],
}


def _build_dynamic_mcqs(skill: str, tier: str, num_questions: int) -> list[dict]:
    """Generate level-adapted MCQs for any skill when not covered or when supplementing bank."""
    pool = [
        {
            "question": f"[{tier}] What should a {skill} component verify FIRST when receiving untrusted external input?",
            "options": [
                "Execute database writes immediately",
                "Validate data types, required fields, and boundary values before processing",
                "Ignore missing fields and return 200 OK",
                "Log the raw password in plain text",
            ],
            "correct_index": 1,
            "explanation": f"Input validation at the boundary prevents downstream failures and security flaws in {skill}.",
            "difficulty": "Core",
            "concept_tag": "Boundary Validation",
        },
        {
            "question": f"[{tier}] How should a resilient {skill} pipeline handle one malformed item inside a batch of 100 items?",
            "options": [
                "Crash the entire service immediately",
                "Isolate the item error with try/except, record/reject it, and continue processing valid items",
                "Silently pretend the malformed item succeeded",
                "Retry the malformed schema forever in an infinite loop",
            ],
            "correct_index": 1,
            "explanation": "Per-item error isolation keeps healthy items moving while exposing clear rejection metrics.",
            "difficulty": "Core",
            "concept_tag": "Error Isolation",
        },
        {
            "question": f"[{tier}] Why are explicit timeouts and concurrency bounds critical in {skill} services?",
            "options": [
                "They prevent stalled dependencies from exhausting thread/connection pools",
                "They make responses larger",
                "They bypass authentication checks",
                "They eliminate the need for unit tests",
            ],
            "correct_index": 0,
            "explanation": "Unbounded fan-out or infinite waits cause cascading outages across microservices.",
            "difficulty": "Deep Dive",
            "concept_tag": "Resilience",
        },
        {
            "question": f"[{tier}] What does idempotency guarantee in a {skill} API or event consumer?",
            "options": [
                "Requests are encrypted with MD5",
                "Repeating the same operation/event ID produces the same final state without duplicate side effects",
                "No database indexes are needed",
                "The server never returns HTTP 4xx errors",
            ],
            "correct_index": 1,
            "explanation": "Idempotency protects against duplicate retries and at-least-once message redelivery.",
            "difficulty": "Deep Dive",
            "concept_tag": "Idempotency",
        },
        {
            "question": f"[{tier}] Which set of test cases best verifies edge-case safety in {skill}?",
            "options": [
                "A single happy-path test",
                "Happy path, empty input, wrong type, and boundary/error-raising assertions",
                "Testing only in production after deployment",
                "Deleting failing tests",
            ],
            "correct_index": 1,
            "explanation": "Testing empty, malformed, and boundary inputs catches real production defects early.",
            "difficulty": "Edge Case",
            "concept_tag": "Testing",
        },
        {
            "question": f"[{tier}] What is the risk of swallowing exceptions inside an empty `except` / `catch` block in {skill}?",
            "options": [
                "Code runs too fast",
                "Failures become silent, corrupting state or hiding root causes during debugging",
                "Memory usage drops to zero",
                "It automatically fixes network outages",
            ],
            "correct_index": 1,
            "explanation": "Always handle, log, or re-raise explicit error types rather than silently ignoring failures.",
            "difficulty": "Core",
            "concept_tag": "Observability",
        },
        {
            "question": f"[{tier}] How should sensitive credentials or API keys be managed in a {skill} application?",
            "options": [
                "Hardcoded directly in frontend React components",
                "Loaded from environment variables / `.env` / secret managers and never committed to Git",
                "Placed inside URL query parameters",
                "Stored in plain-text cookies",
            ],
            "correct_index": 1,
            "explanation": "Keeping secrets in backend environment configuration prevents credential leakage.",
            "difficulty": "Core",
            "concept_tag": "Security",
        },
        {
            "question": f"[{tier}] Why should long functions in {skill} be split into small, single-purpose helpers?",
            "options": [
                "To make code harder to read",
                "To reduce cyclomatic complexity, improve readability, and simplify unit testing",
                "Because Python/JS forbids functions over 10 lines",
                "To double network latency",
            ],
            "correct_index": 1,
            "explanation": "Small focused helpers with shallow nesting are easier to test, review, and maintain.",
            "difficulty": "Core",
            "concept_tag": "Code Quality",
        },
        {
            "question": f"[{tier}] When replacing an O(n) list membership scan inside an n-item loop with a `set` / hash map lookup, what happens to time complexity?",
            "options": [
                "It degrades from O(n) to O(n^2)",
                "It improves from O(n^2) to O(n) average time",
                "It becomes O(2^n)",
                "It has no effect on performance",
            ],
            "correct_index": 1,
            "explanation": "Hash-based `set`/`dict` membership is O(1) average, eliminating quadratic nested scans.",
            "difficulty": "Deep Dive",
            "concept_tag": "Performance",
        },
        {
            "question": f"[{tier}] What should happen before approving a candidate for production client deployment?",
            "options": [
                "Skip assessments if they added skills manually",
                "Verify both technical/MCQ mastery (>= 85%) and proctoring/code-quality checks",
                "Allow candidates to approve their own deployment",
                "Ignore failing edge-case tests",
            ],
            "correct_index": 1,
            "explanation": "Objective evaluation + RBAC manager sign-off ensures genuine client readiness.",
            "difficulty": "Core",
            "concept_tag": "Readiness Gate",
        },
    ]
    return pool[:num_questions]


async def generate_mcq_quiz(req: MCQGenerateRequest, owner_user_id: str) -> MCQQuizResponse:
    associate = store.get_associate(req.associate_id)
    account = store.get_account(req.account_id)
    if not associate or not account:
        raise ValueError("Profile or Job Description not found. Complete Step 1 first.")

    current_score, tier, target_score = _resolve_user_skill_level(associate, account, req.skill_topic)
    count = max(5, min(10, req.num_questions))

    raw_items: list[dict] = []

    # Try live Gemini/OpenAI generation first if key is configured
    llm_res = await llm_client.complete_json(
        system_prompt=(
            "You are a technical interviewer generating an authenticated multiple-choice skill assessment. "
            f"Generate EXACTLY {count} rigorous multiple-choice questions for {req.skill_topic} tailored to {tier} level ({current_score}%). "
            "Return JSON with key `questions`: list of objects {question, options (4 strings), correct_index (0-3 int), explanation, difficulty, concept_tag}."
        ),
        user_prompt=(
            f"Skill: {req.skill_topic}. Level: {tier} ({current_score}% -> {target_score}%). "
            f"Role: {account.account_name}. Count: {count}."
        ),
    )
    if llm_res and isinstance(llm_res.get("questions"), list):
        for q in llm_res["questions"][:count]:
            if (
                isinstance(q, dict)
                and q.get("question")
                and isinstance(q.get("options"), list)
                and len(q["options"]) == 4
                and isinstance(q.get("correct_index"), int)
                and 0 <= q["correct_index"] <= 3
            ):
                raw_items.append(
                    {
                        "question": str(q["question"]),
                        "options": [str(o) for o in q["options"]],
                        "correct_index": int(q["correct_index"]),
                        "explanation": str(q.get("explanation", "Verified answer.")),
                        "difficulty": str(q.get("difficulty", "Core")),
                        "concept_tag": str(q.get("concept_tag", req.skill_topic)),
                    }
                )

    # Local curated bank + dynamic supplement if needed
    if len(raw_items) < count:
        matched_bank = None
        for key, items in MCQ_BANK.items():
            if key.lower() == req.skill_topic.lower() or key.lower() in req.skill_topic.lower() or req.skill_topic.lower() in key.lower():
                matched_bank = items
                break
        if matched_bank:
            for item in matched_bank:
                if len(raw_items) >= count:
                    break
                if not any(r["question"] == item["question"] for r in raw_items):
                    raw_items.append(item)

    if len(raw_items) < count:
        for item in _build_dynamic_mcqs(req.skill_topic, tier, count):
            if len(raw_items) >= count:
                break
            if not any(r["question"] == item["question"] for r in raw_items):
                raw_items.append(item)

    quiz_id = f"mcq-{uuid.uuid4().hex[:8]}"
    stored_items: list[_StoredMCQItem] = []
    public_items: list[MCQQuestionPublic] = []

    for idx, item in enumerate(raw_items[:count], start=1):
        qid = f"q{idx}"
        stored_items.append(
            _StoredMCQItem(
                question_id=qid,
                question=item["question"],
                options=item["options"],
                correct_index=item["correct_index"],
                explanation=item["explanation"],
                difficulty=item.get("difficulty", "Core"),
                concept_tag=item.get("concept_tag", req.skill_topic),
            )
        )
        public_items.append(
            MCQQuestionPublic(
                question_id=qid,
                question=item["question"],
                options=item["options"],
                difficulty=item.get("difficulty", "Core"),
                concept_tag=item.get("concept_tag", req.skill_topic),
            )
        )

    _ACTIVE_QUIZZES[quiz_id] = _StoredQuiz(
        quiz_id=quiz_id,
        owner_user_id=owner_user_id,
        associate_id=req.associate_id,
        account_id=req.account_id,
        skill_topic=req.skill_topic,
        level_label=tier,
        items=stored_items,
    )

    return MCQQuizResponse(
        quiz_id=quiz_id,
        associate_id=req.associate_id,
        account_id=req.account_id,
        skill_topic=req.skill_topic,
        level_label=tier,
        questions=public_items,
    )


def submit_mcq_quiz(req: MCQSubmitRequest, user_id: str, user_role: str) -> MCQSubmitResponse:
    quiz = _ACTIVE_QUIZZES.get(req.quiz_id)
    if not quiz:
        raise ValueError("Quiz session not found or expired. Please generate a new MCQ quiz.")

    if quiz.owner_user_id != user_id and user_role not in {"manager", "delivery_manager", "admin"}:
        raise PermissionError("You are not authorized to submit another user's MCQ assessment.")

    if quiz.submitted:
        raise ValueError("This MCQ quiz has already been submitted. Generate a fresh quiz to retake.")

    quiz.submitted = True
    settings = get_settings()

    results: list[MCQQuestionResult] = []
    correct_count = 0
    for item in quiz.items:
        chosen = req.answers.get(item.question_id)
        is_correct = chosen is not None and int(chosen) == item.correct_index
        if is_correct:
            correct_count += 1
        results.append(
            MCQQuestionResult(
                question_id=item.question_id,
                question=item.question,
                options=item.options,
                chosen_index=chosen,
                correct_index=item.correct_index,
                is_correct=is_correct,
                explanation=item.explanation,
            )
        )

    total = len(quiz.items)
    score_percent = round((correct_count / max(1, total)) * 100.0, 1)
    decision = "PASS" if score_percent >= settings.readiness_threshold else "REMEDIATE"

    bkt_update = update_bkt_after_evaluation(
        associate_id=quiz.associate_id,
        account_id=quiz.account_id,
        skill_topic=quiz.skill_topic,
        consensus_score=score_percent,
    )

    proctoring = req.proctoring or ProctoringReport()
    evaluation = InterviewEvaluationResponse(
        evaluation_id=f"eval-{uuid.uuid4().hex[:6]}",
        associate_id=quiz.associate_id,
        account_id=quiz.account_id,
        skill_topic=f"{quiz.skill_topic} (MCQ)",
        sandbox_result=SandboxResult(
            executed=True,
            passed=(decision == "PASS"),
            passed_tests=correct_count,
            total_tests=total,
            ast_report=ASTReport(language="mcq", syntax_valid=True, static_score=score_percent),
        ),
        debate_rounds=[
            DebateRound(
                round_number=1,
                interviewer_claim=f"Authenticated MCQ Assessment: {correct_count}/{total} answered correctly.",
                interviewer_score=score_percent,
                critic_challenge="Verified against server-side answer key.",
                critic_flags=[],
                critic_score=score_percent,
            )
        ],
        meta_supervisor=MetaSupervisorVerdict(
            consensus_score=score_percent,
            decision=decision,
            remediation_triggered=(decision == "REMEDIATE"),
            remediation_skill=quiz.skill_topic if decision == "REMEDIATE" else None,
            rationale=f"Scored {correct_count}/{total} ({score_percent}%) on {quiz.skill_topic} MCQs.",
            next_step="View your updated Readiness Report." if decision == "PASS" else f"Review {quiz.skill_topic} Study Guide.",
        ),
        bkt_update=bkt_update,
        proctoring=proctoring,
    )
    store.add_evaluation(evaluation)

    if req.schedule_day is not None:
        from app.services.schedule_service import update_schedule_day_progress
        update_schedule_day_progress(
            quiz.associate_id,
            req.schedule_day,
            reading_completed=True,
            assessment_score=score_percent,
        )

    from app.services.notification_service import create_notification
    create_notification(
        user_id=user_id,
        category="score",
        title=f"{quiz.skill_topic} MCQ Quiz: {score_percent}% ({decision})",
        message=f"Answered {correct_count}/{total} correctly. Updated Readiness Score: {bkt_update.acps_score}%.",
        action_tab="dashboard" if decision == "PASS" else "elai",
        action_skill=quiz.skill_topic,
    )

    return MCQSubmitResponse(
        quiz_id=quiz.quiz_id,
        skill_topic=quiz.skill_topic,
        correct_count=correct_count,
        total_questions=total,
        score_percent=score_percent,
        decision=decision,
        bkt_update=bkt_update,
        results=results,
    )
