import re
from app.schemas import CodingKata, ConceptBlock, Flashcard


def _fc(prefix: str, idx: int, front: str, back: str, difficulty: str = "Core") -> Flashcard:
    return Flashcard(id=f"fc-{prefix}-{idx}", front=front, back=back, difficulty=difficulty)


NON_CODING_KEYWORDS = [
    "agile", "scrum", "kanban", "jira", "sprint", "product manage", "project manage",
    "leadership", "communication", "stakeholder", "business analy", "soft skill",
    "presentation", "mentoring", "behavioral", "hr ", "compliance", "governance",
    "risk manage", "manual test", "qa strategy", "test plan", "ui/ux", "ux research",
    "figma", "design thinking", "marketing", "sales", "operations", "scrum master",
    "people manage", "negotiation", "time management", "client handling", "itil",
]

CODING_OVERRIDE_KEYWORDS = [
    "python", "java", "javascript", "typescript", "react", "angular", "vue", "node",
    "spring", "sql", "postgres", "mysql", "sqlite", "git", "github", "gitlab",
    "matplotlib", "seaborn", "pyplot", "plotly", "fastapi", "django", "flask",
    "kafka", "concurrency", "async", "docker", "kubernetes", "aws", "c++", "c#",
    "golang", "rust", "coding", "programming", "algorithm", "playwright", "selenium",
]


def detect_skill_environment(skill: str) -> str:
    """
    Determine the adaptive assessment environment for any skill:
    'java' | 'python_dataviz' | 'python' | 'javascript' | 'git' | 'sql' | 'non_coding'
    """
    low = (skill or "").strip().lower()

    if any(k in low for k in ["matplotlib", "seaborn", "pyplot", "data visual", "dataviz", "plotly", "bokeh", "charting"]):
        return "python_dataviz"

    if any(k in low for k in ["git", "github", "gitlab", "bitbucket", "version control"]):
        return "git"

    if any(k in low for k in ["spring", "hibernate", "maven", "gradle", "jvm"]) or re.search(r"\bjava\b", low):
        return "java"

    if any(k in low for k in ["javascript", "typescript", "react", "next.js", "nodejs", "node.js", "angular", "vue", "express"]):
        return "javascript"

    if any(k in low for k in ["sql", "postgres", "mysql", "oracle", "sqlite", "rdbms", "database"]):
        return "sql"

    has_non_coding = any(k in low for k in NON_CODING_KEYWORDS)
    has_coding = any(k in low for k in CODING_OVERRIDE_KEYWORDS)
    if has_non_coding and not has_coding:
        return "non_coding"

    return "python"


def build_env_module(skill: str, tier: str, current: int, target: int, env: str) -> dict:
    """Build language/environment-specific concepts, flashcards, and assessment kata."""
    if env == "java":
        return _build_java_module(skill, tier, current, target)
    if env == "python_dataviz":
        return _build_dataviz_module(skill, tier, current, target)
    if env == "git":
        return _build_git_module(skill, tier, current, target)
    if env == "sql":
        return _build_sql_module(skill, tier, current, target)
    if env == "non_coding":
        return _build_non_coding_module(skill, tier, current, target)
    if env == "javascript":
        return _build_js_generic_module(skill, tier, current, target)
    return {}


def _build_java_module(skill: str, tier: str, current: int, target: int) -> dict:
    is_jwt = "jwt" in skill.lower() or "security" in skill.lower()
    concepts = [
        ConceptBlock(
            title=f"1. Type-Safe Service Boundaries in {skill} (Java)",
            explanation=(
                f"At {current}% toward {target}% in {skill}, validate null references, empty collections, and invalid inputs "
                "at method boundaries using explicit guards and IllegalArgumentException."
            ),
            code_example=(
                "if (records == null) {\n"
                "    throw new IllegalArgumentException(\"records cannot be null\");\n"
                "}"
            ),
        ),
        ConceptBlock(
            title=f"2. Exception Isolation & Collections in Java",
            explanation=(
                "Handle untrusted/malformed records inside try/catch blocks so healthy sibling records succeed while invalid items are safely recorded."
            ),
            code_example=(
                "try {\n"
                "    double score = Double.parseDouble(String.valueOf(row.get(\"score\")));\n"
                "} catch (NumberFormatException ex) {\n"
                "    invalidCount++;\n"
                "}"
            ),
        ),
    ]
    pitfalls = [
        "Throwing NullPointerException on missing Map keys or null collection inputs",
        "Using `==` instead of `.equals()` for String comparison in Java",
        "Leaving Spring Security / service methods without input & boundary validation",
    ]
    flashcards = [
        _fc("java", 1, f"Why never use `==` to compare Strings in {skill} (Java)?", "`==` checks object reference identity; `.equals()` checks actual String value equality.", "Core"),
        _fc("java", 2, "Which unchecked exception best signals an invalid caller argument in Java?", "`IllegalArgumentException` (or `Objects.requireNonNull` / Spring `@Valid` DTO validation).", "Core"),
        _fc("java", 3, "How do you prevent Spring Security / microservice filter chains from leaking state?", "Use stateless `OncePerRequestFilter`, validate issuer/expiry claims, and never trust unverified tokens.", "Deep Dive"),
        _fc("java", 4, "Why wrap Map key lookups cleanly when parsing dynamic payloads in Java?", "`Map.get(key)` returns `null` if absent—always null-check before unboxing or casting.", "Edge Case"),
    ]

    if is_jwt:
        kata = CodingKata(
            title="Java Spring Security JWT Claim Validator",
            language="java",
            interview_question=f"[{tier}] How do you enforce stateless JWT claim & RBAC validation in Java / Spring Security?",
            prompt=(
                "Complete `public class Solution` with:\n"
                "`public static boolean validateJwtClaims(Map<String, Object> claims, String expectedIssuer, long nowSec)`:\n"
                "- Throw `IllegalArgumentException` if `claims == null` or `expectedIssuer == null`.\n"
                "- Verify non-empty `sub`, `iss` matching `expectedIssuer`, and `exp > nowSec`.\n"
                "- Return `true` only if `roles` is a non-empty `List` and all checks pass."
            ),
            starter_code=(
                "import java.util.*;\n\n"
                "public class Solution {\n"
                "    public static boolean validateJwtClaims(Map<String, Object> claims, String expectedIssuer, long nowSec) {\n"
                "        // TODO: Guard nulls, validate sub/iss/exp/roles cleanly.\n"
                "        return false;\n"
                "    }\n"
                "}\n"
            ),
            sample_strong_answer=(
                "In Java and Spring Security, we enforce stateless JWT validation inside a OncePerRequestFilter: "
                "we validate non-null payloads with IllegalArgumentException, verify iss using equals, check exp boundary against current time, "
                "and reject empty RBAC roles inside clean try/catch error handling."
            ),
            sample_strong_code=(
                "import java.util.*;\n\n"
                "public class Solution {\n"
                "    public static boolean validateJwtClaims(Map<String, Object> claims, String expectedIssuer, long nowSec) {\n"
                "        if (claims == null || expectedIssuer == null || expectedIssuer.isBlank()) {\n"
                "            throw new IllegalArgumentException(\"Claims and expectedIssuer are required\");\n"
                "        }\n"
                "        try {\n"
                "            Object sub = claims.get(\"sub\");\n"
                "            Object iss = claims.get(\"iss\");\n"
                "            Object expObj = claims.get(\"exp\");\n"
                "            Object rolesObj = claims.get(\"roles\");\n"
                "            if (sub == null || String.valueOf(sub).isBlank()) return false;\n"
                "            if (!expectedIssuer.equals(String.valueOf(iss))) return false;\n"
                "            long exp = ((Number) expObj).longValue();\n"
                "            if (exp <= nowSec) return false;\n"
                "            if (!(rolesObj instanceof List) || ((List<?>) rolesObj).isEmpty()) return false;\n"
                "            return true;\n"
                "        } catch (ClassCastException | NullPointerException ex) {\n"
                "            return false;\n"
                "        }\n"
                "    }\n"
                "}\n"
            ),
            sample_weak_answer="Just accept any token that has a sub string.",
            sample_weak_code=(
                "import java.util.*;\n\n"
                "public class Solution {\n"
                "    public static boolean validateJwtClaims(Map<String, Object> claims, String expectedIssuer, long nowSec) {\n"
                "        return true;\n"
                "    }\n"
                "}\n"
            ),
            test_cases=[
                "Map<String, Object> ok = new HashMap<>(); ok.put(\"sub\", \"u1\"); ok.put(\"iss\", \"bfsi\"); ok.put(\"exp\", 2000L); ok.put(\"roles\", Arrays.asList(\"ADMIN\")); if (!Solution.validateJwtClaims(ok, \"bfsi\", 1500L)) throw new AssertionError(\"Valid token failed\");",
                "Map<String, Object> badExp = new HashMap<>(); badExp.put(\"sub\", \"u1\"); badExp.put(\"iss\", \"bfsi\"); badExp.put(\"exp\", 1000L); badExp.put(\"roles\", Arrays.asList(\"USER\")); if (Solution.validateJwtClaims(badExp, \"bfsi\", 1500L)) throw new AssertionError(\"Expired token allowed\");",
                "boolean threw = false; try { Solution.validateJwtClaims(null, \"bfsi\", 1500L); } catch (IllegalArgumentException e) { threw = true; } if (!threw) throw new AssertionError(\"Expected IllegalArgumentException on null claims\");",
            ],
            expected_concepts=["null check", "OncePerRequestFilter", "iss/exp validation", "IllegalArgumentException"],
        )
    else:
        kata = CodingKata(
            title=f"{skill} ({tier}) Java Validation & Filtering",
            language="java",
            interview_question=f"[{tier}] How do you validate untrusted payloads and isolate malformed records safely in Java ({skill})?",
            prompt=(
                "Implement `public class Solution` with:\n"
                "`public static Map<String, Integer> evaluateRecords(List<Map<String, Object>> records)`:\n"
                "- Throw `IllegalArgumentException` if `records == null`.\n"
                "- Count records where `id` is a non-blank String and `score >= 0` into `'valid'`, else `'invalid'`.\n"
                "- Wrap parsing in `try/catch` so malformed entries increment `'invalid'` without crashing."
            ),
            starter_code=(
                "import java.util.*;\n\n"
                "public class Solution {\n"
                "    public static Map<String, Integer> evaluateRecords(List<Map<String, Object>> records) {\n"
                "        // TODO: Guard null records, validate id & score >= 0, isolate exceptions.\n"
                "        return Map.of(\"valid\", 0, \"invalid\", 0);\n"
                "    }\n"
                "}\n"
            ),
            sample_strong_answer=(
                f"In {skill} (Java), we enforce null safety at the method boundary by throwing IllegalArgumentException, "
                "use collections cleanly with defensive type checks, and wrap numeric parsing inside try/catch blocks "
                "so invalid entries are isolated without failing valid items."
            ),
            sample_strong_code=(
                "import java.util.*;\n\n"
                "public class Solution {\n"
                "    public static Map<String, Integer> evaluateRecords(List<Map<String, Object>> records) {\n"
                "        if (records == null) {\n"
                "            throw new IllegalArgumentException(\"records cannot be null\");\n"
                "        }\n"
                "        int valid = 0;\n"
                "        int invalid = 0;\n"
                "        for (Map<String, Object> rec : records) {\n"
                "            if (rec == null) {\n"
                "                invalid++;\n"
                "                continue;\n"
                "            }\n"
                "            try {\n"
                "                Object idObj = rec.get(\"id\");\n"
                "                Object scoreObj = rec.get(\"score\");\n"
                "                String id = idObj == null ? \"\" : String.valueOf(idObj).trim();\n"
                "                double score = Double.parseDouble(String.valueOf(scoreObj));\n"
                "                if (!id.isEmpty() && score >= 0) {\n"
                "                    valid++;\n"
                "                } else {\n"
                "                    invalid++;\n"
                "                }\n"
                "            } catch (Exception ex) {\n"
                "                invalid++;\n"
                "            }\n"
                "        }\n"
                "        Map<String, Integer> out = new HashMap<>();\n"
                "        out.put(\"valid\", valid);\n"
                "        out.put(\"invalid\", invalid);\n"
                "        return out;\n"
                "    }\n"
                "}\n"
            ),
            sample_weak_answer="Loop over records and return their size.",
            sample_weak_code=(
                "import java.util.*;\n\n"
                "public class Solution {\n"
                "    public static Map<String, Integer> evaluateRecords(List<Map<String, Object>> records) {\n"
                "        return Map.of(\"valid\", records.size(), \"invalid\", 0);\n"
                "    }\n"
                "}\n"
            ),
            test_cases=[
                "List<Map<String, Object>> list = new ArrayList<>(); Map<String, Object> a = new HashMap<>(); a.put(\"id\", \"e1\"); a.put(\"score\", 90); list.add(a); Map<String, Object> b = new HashMap<>(); b.put(\"id\", \"\"); b.put(\"score\", -5); list.add(b); Map<String, Integer> res = Solution.evaluateRecords(list); if (res.get(\"valid\") != 1 || res.get(\"invalid\") != 1) throw new AssertionError(\"Wrong counts\");",
                "Map<String, Integer> emptyRes = Solution.evaluateRecords(Collections.emptyList()); if (emptyRes.get(\"valid\") != 0 || emptyRes.get(\"invalid\") != 0) throw new AssertionError(\"Empty list mismatch\");",
                "boolean threw = false; try { Solution.evaluateRecords(null); } catch (IllegalArgumentException e) { threw = true; } if (!threw) throw new AssertionError(\"Expected IllegalArgumentException\");",
            ],
            expected_concepts=["IllegalArgumentException", "try/catch error isolation", "null boundary guard"],
        )

    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def _build_dataviz_module(skill: str, tier: str, current: int, target: int) -> dict:
    concepts = [
        ConceptBlock(
            title="1. Object-Oriented Matplotlib (`fig, ax = plt.subplots()`)",
            explanation=(
                f"In {skill} ({current}% -> {target}%), always prefer the explicit object-oriented Matplotlib API (`fig, ax = plt.subplots()`) "
                "over stateful `plt.plot()` so multi-panel charts stay deterministic and memory-safe with `plt.close(fig)`."
            ),
            code_example=(
                "import matplotlib.pyplot as plt\n\n"
                "fig, ax = plt.subplots(figsize=(8, 4))\n"
                "ax.bar(categories, values)\n"
                "ax.set_title('Monthly Revenue')\n"
                "ax.set_xlabel('Month')\n"
                "ax.set_ylabel('USD')"
            ),
        ),
        ConceptBlock(
            title="2. Statistical Charts with Seaborn (`sns.barplot` / `sns.heatmap`)",
            explanation=(
                "Combine Seaborn's high-level statistical plots (`sns.barplot`, `sns.lineplot`, `sns.heatmap`) with Matplotlib Axes "
                "(`ax=...`) and validate non-empty datasets before plotting."
            ),
            code_example=(
                "import seaborn as sns\n\n"
                "sns.set_theme(style='whitegrid')\n"
                "sns.barplot(data=data, x='category', y='total', ax=ax)\n"
                "ax.set_title('Category Performance')"
            ),
        ),
        ConceptBlock(
            title="3. Data Validation, Missing Values & Memory Cleanup",
            explanation=(
                "Never pass empty lists or non-numeric strings straight into `pyplot` / `seaborn`. Guard empty collections, coerce numeric values inside try/except, label axes clearly, and close figures."
            ),
            code_example=(
                "if not records:\n"
                "    raise ValueError('Cannot build chart from empty dataset')"
            ),
        ),
    ]
    pitfalls = [
        "Forgetting axis labels (`set_xlabel`, `set_ylabel`) and chart titles",
        "Mutating global pyplot state without closing figures (`plt.close(fig)`)",
        "Crashing on empty datasets or malformed string values inside numeric series",
    ]
    flashcards = [
        _fc("viz", 1, "Why prefer `fig, ax = plt.subplots()` over global `plt.plot()`?", "The explicit Figure/Axes API prevents state leakage across plots and cleanly supports multi-subplot layouts.", "Core"),
        _fc("viz", 2, "How do Seaborn and Matplotlib work together?", "Seaborn builds on Matplotlib; pass `ax=ax` to `sns.barplot` or `sns.lineplot` to customize titles and labels cleanly.", "Core"),
        _fc("viz", 3, "Why call `plt.close(fig)` in backend or batch visualization scripts?", "Matplotlib retains figures in memory until explicitly closed, which otherwise leaks RAM.", "Deep Dive"),
        _fc("viz", 4, "What edge cases must a charting function guard against first?", "Empty inputs, mismatched x/y lengths, non-numeric values, and missing dictionary keys.", "Edge Case"),
    ]
    kata = CodingKata(
        title=f"{skill} ({tier}): Matplotlib & Seaborn Chart Builder",
        language="python",
        interview_question=f"[{tier}] How do you build a clean, reusable chart with Matplotlib (pyplot) and Seaborn while guarding empty or malformed data?",
        prompt=(
            "Implement `build_metric_chart(records: list, title: str = 'Skill Metrics') -> dict` using `matplotlib.pyplot` and `seaborn`:\n"
            "- Raise `ValueError` if `records` is not a non-empty list.\n"
            "- Safely extract `'label'` and numeric `'value'` (skipping malformed items with `try/except`).\n"
            "- Create `fig, ax = plt.subplots()`, plot with `sns.barplot` (or `ax.bar`), and set `ax.set_title(title)`, `ax.set_xlabel('Category')`, and `ax.set_ylabel('Value')`.\n"
            "- Close the figure safely and return `{'title': ax.get_title(), 'xlabel': ax.get_xlabel(), 'ylabel': ax.get_ylabel(), 'points': len(labels)}`."
        ),
        starter_code=(
            "import matplotlib.pyplot as plt\n"
            "import seaborn as sns\n\n"
            "def build_metric_chart(records: list, title: str = 'Skill Metrics') -> dict:\n"
            "    # TODO: Validate non-empty records list, parse label & float(value) safely,\n"
            "    # build subplots with seaborn/pyplot, label title/xlabel/ylabel, and close fig.\n"
            "    pass\n"
        ),
        sample_strong_answer=(
            "Using matplotlib.pyplot and seaborn, we first validate that records is a non-empty list and raise ValueError on bad input, "
            "parse label and numeric values safely inside try/except, render via object-oriented plt.subplots and sns.barplot with explicit title, xlabel, and ylabel, "
            "and close the figure to avoid memory leaks in production visualization pipelines."
        ),
        sample_strong_code=(
            "import matplotlib.pyplot as plt\n"
            "import seaborn as sns\n\n"
            "def build_metric_chart(records: list, title: str = 'Skill Metrics') -> dict:\n"
            "    if not isinstance(records, list) or len(records) == 0:\n"
            "        raise ValueError('records must be a non-empty list')\n"
            "    labels, values = [], []\n"
            "    for rec in records:\n"
            "        try:\n"
            "            lbl = str(rec.get('label', '')).strip()\n"
            "            val = float(rec.get('value'))\n"
            "            if lbl:\n"
            "                labels.append(lbl)\n"
            "                values.append(val)\n"
            "        except (AttributeError, TypeError, ValueError):\n"
            "            continue\n"
            "    if not labels:\n"
            "        raise ValueError('No valid numeric points to plot')\n"
            "    fig, ax = plt.subplots()\n"
            "    sns.barplot(data={'label': labels, 'value': values}, x='label', y='value', ax=ax)\n"
            "    ax.set_title(title)\n"
            "    ax.set_xlabel('Category')\n"
            "    ax.set_ylabel('Value')\n"
            "    out = {\n"
            "        'title': ax.get_title(),\n"
            "        'xlabel': ax.get_xlabel(),\n"
            "        'ylabel': ax.get_ylabel(),\n"
            "        'points': len(labels),\n"
            "    }\n"
            "    plt.close(fig)\n"
            "    return out\n"
        ),
        sample_weak_answer="Call plt.plot on the raw data directly.",
        sample_weak_code=(
            "import matplotlib.pyplot as plt\n"
            "def build_metric_chart(records: list, title: str = 'Skill Metrics') -> dict:\n"
            "    plt.plot([1, 2], [3, 4])\n"
            "    return {'points': 0}\n"
        ),
        test_cases=[
            "res = build_metric_chart([{'label': 'Q1', 'value': 42}, {'label': 'Q2', 'value': '58'}, {'label': 'bad', 'value': 'nan_txt'}], 'Quarterly'); assert res['points'] == 2 and res['title'] == 'Quarterly' and res['xlabel'] == 'Category' and res['ylabel'] == 'Value'",
            "try:\n    build_metric_chart([])\n    assert False, 'Expected ValueError'\nexcept ValueError:\n    pass",
        ],
        expected_concepts=["matplotlib subplots", "seaborn barplot", "axis labeling", "empty data validation"],
    )
    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def _build_git_module(skill: str, tier: str, current: int, target: int) -> dict:
    concepts = [
        ConceptBlock(
            title="1. Feature Branching & Clean History",
            explanation=(
                f"In {skill} ({current}% -> {target}%), never commit directly onto `main`. Always create a focused feature branch with `git checkout -b` or `git switch -c`, inspect diffs, and write clear commits."
            ),
            code_example=(
                "git checkout -b feature/login-fix\n"
                "git status\n"
                "git add src/\n"
                "git commit -m \"feat: add auth validation\""
            ),
        ),
        ConceptBlock(
            title="2. Safe Syncing, Rebasing & Force-With-Lease",
            explanation=(
                "Before opening a Pull Request on GitHub, sync with `git fetch origin` and `git rebase origin/main` (or merge). If you must update a rebased feature branch, use `--force-with-lease` — never force push to `main`."
            ),
            code_example=(
                "git fetch origin\n"
                "git rebase origin/main\n"
                "git push -u origin feature/login-fix"
            ),
        ),
    ]
    pitfalls = [
        "Running `git push --force origin main` and overwriting teammate commits",
        "Committing `.env` secrets or build artifacts (`node_modules/`, `.venv/`)",
        "Skipping `git fetch` / `git status` before resolving merge conflicts",
    ]
    flashcards = [
        _fc("git", 1, "Why prefer `git push --force-with-lease` over `--force` on a feature branch?", "`--force-with-lease` aborts if someone else pushed newer commits you haven't fetched yet.", "Edge Case"),
        _fc("git", 2, "What does `git fetch origin` do compared to `git pull`?", "`git fetch` updates remote-tracking refs without altering your working tree; `git pull` fetches and immediately merges/rebases.", "Core"),
        _fc("git", 3, "How do you cleanly replay your feature commits on top of the latest `origin/main`?", "Run `git fetch origin` followed by `git rebase origin/main`.", "Deep Dive"),
        _fc("git", 4, "How do you keep secrets like `.env` out of GitHub?", "List `.env` in `.gitignore` and verify with `git status` before `git add`.", "Core"),
    ]
    kata = CodingKata(
        title=f"{skill} ({tier}): Safe Feature Branch & PR Workflow",
        language="git",
        interview_question=f"[{tier}] Write the exact Git & GitHub CLI command workflow to branch from main, stage & commit changes, sync safely with origin/main, and push your PR branch.",
        prompt=(
            "Write a clean sequence of shell commands (one command per line) that:\n"
            "1. Creates a new branch `feature/readiness-api` (`git checkout -b` or `git switch -c`).\n"
            "2. Checks working tree status (`git status`) and stages + commits (`git add` + `git commit -m \"...\"`).\n"
            "3. Syncs safely (`git fetch origin` + `git rebase origin/main`).\n"
            "4. Pushes the feature branch (`git push -u origin feature/readiness-api`) WITHOUT force-pushing to `main`."
        ),
        starter_code=(
            "# Enter your Git commands below (one command per line):\n"
            "git status\n"
        ),
        sample_strong_answer=(
            "We isolate work using git checkout -b on a feature branch, verify changes with git status before git commit, "
            "run git fetch origin and git rebase origin/main to resolve any conflicts cleanly prior to opening a GitHub pull request, "
            "and push the branch without touching protected main or force-pushing."
        ),
        sample_strong_code=(
            "git checkout -b feature/readiness-api\n"
            "git status\n"
            "git add .\n"
            "git commit -m \"feat: add readiness validation endpoint\"\n"
            "git fetch origin\n"
            "git rebase origin/main\n"
            "git push -u origin feature/readiness-api\n"
        ),
        sample_weak_answer="Just push straight to main.",
        sample_weak_code="git add .\ngit push origin main\n",
        test_cases=[
            "assert any('checkout -b' in c or 'switch -c' in c for c in commands), 'Create a feature branch using git checkout -b or git switch -c'",
            "assert any(c.startswith('git commit') for c in commands), 'Include a git commit -m step'",
            "assert any('git fetch' in c for c in commands) and any('rebase' in c or 'merge' in c for c in commands), 'Sync safely with git fetch origin and git rebase origin/main'",
            "assert any(c.startswith('git push') and 'feature/' in c for c in commands), 'Push your feature/readiness-api branch with git push -u origin ...'",
        ],
        expected_concepts=["feature branch", "git fetch & rebase", "safe push", "commit hygiene"],
    )
    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def _build_sql_module(skill: str, tier: str, current: int, target: int) -> dict:
    concepts = [
        ConceptBlock(
            title=f"1. Joins, Aggregations & NULL Safety in {skill}",
            explanation=(
                f"In {skill} ({current}% -> {target}%), handle NULL numeric columns with `COALESCE(col, 0)`, filter rows with `WHERE` before grouping (`GROUP BY`), and return deterministic ordering via `ORDER BY`."
            ),
            code_example=(
                "SELECT department, COALESCE(SUM(amount), 0) AS total_spend\n"
                "FROM expenses\n"
                "WHERE status = 'APPROVED'\n"
                "GROUP BY department\n"
                "ORDER BY department ASC;"
            ),
        ),
    ]
    pitfalls = [
        "Filtering aggregated values in `WHERE` instead of `HAVING`",
        "Letting NULL values propagate out of `SUM` or arithmetic joins without `COALESCE`",
    ]
    flashcards = [
        _fc("sql", 1, "What is the difference between `WHERE` and `HAVING`?", "`WHERE` filters raw rows before grouping; `HAVING` filters groups after `GROUP BY` aggregation.", "Core"),
        _fc("sql", 2, "Why wrap nullable numeric columns in `COALESCE(col, 0)`?", "SQL arithmetic with NULL yields NULL; `COALESCE` substitutes a safe fallback value.", "Core"),
        _fc("sql", 3, "Why add an explicit `ORDER BY` on analytical queries?", "Without `ORDER BY`, relational databases make zero guarantees about result row order.", "Deep Dive"),
        _fc("sql", 4, "When use `LEFT JOIN` instead of `INNER JOIN`?", "When you need to preserve rows from the left table even if no matching row exists in the right table.", "Edge Case"),
    ]
    kata = CodingKata(
        title=f"{skill} ({tier}): Department Score Aggregation Query",
        language="sql",
        interview_question=f"[{tier}] How do you aggregate relational records accurately with filtering, NULL safety, and deterministic ordering in SQL?",
        prompt=(
            "Write a single SQL `SELECT` query against table `assessments(associate_id TEXT, skill TEXT, score INTEGER, status TEXT)`:\n"
            "- Filter `WHERE status = 'PASS'`.\n"
            "- Group by `skill` returning `(skill, COUNT(*) AS pass_count, ROUND(AVG(COALESCE(score, 0)), 1) AS avg_score)`.\n"
            "- Order results by `skill ASC`."
        ),
        starter_code=(
            "-- Write your SQL SELECT query below:\n"
            "SELECT skill\n"
            "FROM assessments;\n"
        ),
        sample_strong_answer=(
            "We filter valid PASS records with WHERE before GROUP BY aggregation, wrap nullable scores with COALESCE, "
            "compute count and average aggregates, and enforce deterministic ordering using ORDER BY skill ASC."
        ),
        sample_strong_code=(
            "SELECT skill, COUNT(*) AS pass_count, ROUND(AVG(COALESCE(score, 0)), 1) AS avg_score\n"
            "FROM assessments\n"
            "WHERE status = 'PASS'\n"
            "GROUP BY skill\n"
            "ORDER BY skill ASC;\n"
        ),
        sample_weak_answer="Select everything from the table.",
        sample_weak_code="SELECT * FROM assessments;\n",
        test_cases=[
            "conn = sqlite3.connect(':memory:'); conn.execute('CREATE TABLE assessments (associate_id TEXT, skill TEXT, score INTEGER, status TEXT)'); conn.executemany('INSERT INTO assessments VALUES (?, ?, ?, ?)', [('a1', 'Python', 90, 'PASS'), ('a2', 'Python', 86, 'PASS'), ('a3', 'Python', 40, 'FAIL'), ('a4', 'SQL', 88, 'PASS')]); rows = conn.execute(USER_SQL).fetchall(); assert rows == [('Python', 2, 88.0), ('SQL', 1, 88.0)], f'Got {rows}'",
        ],
        expected_concepts=["WHERE vs GROUP BY", "COALESCE null safety", "ORDER BY"],
    )
    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def _build_non_coding_module(skill: str, tier: str, current: int, target: int) -> dict:
    concepts = [
        ConceptBlock(
            title=f"1. Core Principles & Decision Frameworks in {skill}",
            explanation=(
                f"Since {skill} is a non-coding / strategic capability ({current}% -> {target}%), mastery is measured by structured communication, "
                "stakeholder alignment, measurable outcomes, and clear risk trade-offs rather than programming syntax."
            ),
            code_example="",
        ),
        ConceptBlock(
            title=f"2. Structuring High-Impact Answers (Situation -> Action -> Metric)",
            explanation=(
                "In internal hiring and client panels, ground every answer with: 1) Stakeholder context & priority, "
                "2) Concrete trade-offs and mitigation steps, and 3) Measurable metrics or feedback loops."
            ),
            code_example="",
        ),
    ]
    pitfalls = [
        f"Giving vague, generic answers in {skill} without clear priorities or measurable outcomes",
        "Ignoring stakeholder trade-offs, timeline risks, or feedback iteration",
    ]
    flashcards = [
        _fc("nc", 1, f"What makes an interview answer stand out in {skill}?", "Clear stakeholder alignment, explicit prioritization criteria, risk mitigation, and measurable outcomes.", "Core"),
        _fc("nc", 2, "How should you explain a difficult trade-off under tight deadlines?", "State the options evaluated, risks/constraints of each, stakeholder decision, and the metric used to track impact.", "Deep Dive"),
        _fc("nc", 3, "How do you identify root cause instead of treating symptoms?", "Use structured retro/5-Whys analysis, validate assumptions with data, and implement a repeatable feedback iteration.", "Edge Case"),
        _fc("nc", 4, f"Why is {skill} evaluated without a code editor here?", "DeploySense AI adapts the assessment workspace to match each skill—using scenario & verbal evaluation instead of irrelevant coding tests.", "Core"),
    ]
    kata = CodingKata(
        title=f"{skill} ({tier}): Scenario & Decision Assessment",
        language="non_coding",
        interview_question=(
            f"[{tier}] In {skill}, a key client milestone is slipping due to changing priorities and conflicting stakeholder requests. "
            "Explain step-by-step how you align stakeholders, manage scope & risk trade-offs, and measure recovery metrics."
        ),
        prompt=(
            f"Conceptual / Scenario Assessment (No Coding Required for {skill}):\n"
            "- Explain how you gather stakeholder requirements and set clear scope & priority criteria.\n"
            "- Describe concrete risk mitigation steps and timeline communication cadence.\n"
            "- Define the measurable outcome metrics and iterative feedback loop you track."
        ),
        starter_code="",
        sample_strong_answer=(
            f"In {skill}, I first align every stakeholder on core business priorities and root cause risks rather than reacting ad hoc. "
            "I break down scope vs timeline trade-offs transparently, establish clear communication checkpoints, "
            "and track measurable delivery outcomes through regular feedback and iteration cycles."
        ),
        sample_strong_code="",
        sample_weak_answer="I would tell the team to work faster and finish everything.",
        sample_weak_code="",
        test_cases=[],
        expected_concepts=["stakeholder alignment", "priority & scope trade-offs", "risk mitigation", "measurable metrics"],
    )
    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def _build_js_generic_module(skill: str, tier: str, current: int, target: int) -> dict:
    concepts = [
        ConceptBlock(
            title=f"1. Defensive Input & Type Validation in {skill} (JavaScript)",
            explanation=(
                f"At {current}% toward {target}% in {skill}, validate arrays/objects at function boundaries (`Array.isArray`, type checks) and return immutable updates."
            ),
            code_example=(
                "if (!Array.isArray(records)) {\n"
                "  throw new Error('Expected records array');\n"
                "}"
            ),
        ),
    ]
    pitfalls = [
        "Mutating caller arrays/objects in place",
        "Skipping null/undefined or non-array guards",
    ]
    flashcards = [
        _fc("jsg", 1, "Why use `Array.isArray(x)` instead of `typeof x === 'object'`?", "`typeof []` and `typeof null` both return `'object'`; `Array.isArray` safely checks arrays.", "Core"),
        _fc("jsg", 2, "How do you isolate bad records cleanly in JavaScript?", "Wrap per-record validation inside `try/catch` and return structured summary counts.", "Deep Dive"),
    ]
    kata = CodingKata(
        title=f"{skill} ({tier}) JavaScript Validation & Error Isolation",
        language="javascript",
        interview_question=f"[{tier}] How do you validate untrusted payloads and isolate malformed records in {skill} (JavaScript)?",
        prompt=(
            "Implement `evaluatePayload(records)` in JavaScript:\n"
            "- Throw `new Error(...)` if `!Array.isArray(records)`.\n"
            "- Count records with non-empty `id` and numeric `score >= 0` as `validCount`, else `invalidCount`.\n"
            "- Return `{ validCount, invalidCount }`."
        ),
        starter_code=(
            "function evaluatePayload(records) {\n"
            "  // TODO: Validate Array.isArray(records), handle malformed entries with try/catch.\n"
            "  return { validCount: 0, invalidCount: 0 };\n"
            "}\n"
        ),
        sample_strong_answer=(
            f"In {skill} (JavaScript), we validate inputs with Array.isArray, throw explicit Errors on bad contracts, "
            "and wrap record inspection in try/catch while keeping state updates immutable and tested."
        ),
        sample_strong_code=(
            "function evaluatePayload(records) {\n"
            "  if (!Array.isArray(records)) {\n"
            "    throw new Error('records must be an array');\n"
            "  }\n"
            "  let validCount = 0;\n"
            "  let invalidCount = 0;\n"
            "  for (const rec of records) {\n"
            "    try {\n"
            "      const hasId = Boolean(rec && String(rec.id || '').trim());\n"
            "      const score = Number(rec.score);\n"
            "      if (hasId && !Number.isNaN(score) && score >= 0) {\n"
            "        validCount += 1;\n"
            "      } else {\n"
            "        invalidCount += 1;\n"
            "      }\n"
            "    } catch (err) {\n"
            "      invalidCount += 1;\n"
            "    }\n"
            "  }\n"
            "  return { validCount, invalidCount };\n"
            "}\n"
        ),
        sample_weak_answer="Loop through records and count length.",
        sample_weak_code="function evaluatePayload(records) { return { validCount: records.length, invalidCount: 0 }; }\n",
        test_cases=[
            "const r = evaluatePayload([{ id: 'a', score: 90 }, { id: '', score: 10 }]); assert.deepStrictEqual(r, { validCount: 1, invalidCount: 1 });",
            "assert.deepStrictEqual(evaluatePayload([]), { validCount: 0, invalidCount: 0 });",
            "assert.throws(() => evaluatePayload(null));",
        ],
        expected_concepts=["Array.isArray validation", "try/catch error handling", "boundary checks"],
    )
    return {"concepts": concepts, "pitfalls": pitfalls, "flashcards": flashcards, "kata": kata}


def env_tutor_lessons(skill: str, tier: str, current: int, target: int, env: str) -> list[ConceptBlock]:
    """Supplement tutor lessons in the exact environment/language of the skill."""
    if env == "java":
        return [
            ConceptBlock(
                title=f"Lesson: Clean OOP & Null-Safety in {skill} (Java)",
                explanation=f"At {current}% -> {target}%, keep Java methods cohesive, validate nulls immediately, and return immutable/safe collections.",
                code_example="if (input == null || input.isBlank()) throw new IllegalArgumentException(\"Invalid input\");",
            ),
            ConceptBlock(
                title="Lesson: Exception Handling & Checked vs Unchecked Contracts",
                explanation="Use try/catch cleanly when parsing external payloads and throw `IllegalArgumentException` on broken method preconditions.",
                code_example="try { return Integer.parseInt(raw); } catch (NumberFormatException e) { return -1; }",
            ),
            ConceptBlock(
                title="Lesson: Avoiding String & Map Pitfalls in Java",
                explanation="Always use `.equals()` for Strings and guard `map.get(key)` against null before casting.",
                code_example="Object val = map.getOrDefault(\"score\", 0);",
            ),
            ConceptBlock(
                title="Lesson: Unit Testing Edge Cases with Assertions",
                explanation="Verify happy path, empty `Collections.emptyList()`, and `null` input throwing `IllegalArgumentException`.",
                code_example="assertEquals(0, Solution.evaluateRecords(Collections.emptyList()).get(\"valid\"));",
            ),
        ]
    if env == "git":
        return [
            ConceptBlock(
                title="Lesson: Branch Isolation & Meaningful Commit Messages",
                explanation=f"Keep every change in its own `feature/*` branch and verify changed files with `git status` and `git diff`.",
                code_example="git switch -c feature/fix-validation\ngit diff --staged",
            ),
            ConceptBlock(
                title="Lesson: Rebasing vs Merging Before Opening a PR",
                explanation="Fetch upstream changes cleanly and replay local commits with `git rebase origin/main` before pushing.",
                code_example="git fetch origin\ngit rebase origin/main",
            ),
            ConceptBlock(
                title="Lesson: Recovering Safely Without Destructive Force Pushes",
                explanation="Never run `git push --force origin main`; inspect reflog or push feature branches with `--force-with-lease`.",
                code_example="git push --force-with-lease origin feature/fix-validation",
            ),
        ]
    if env == "sql":
        return [
            ConceptBlock(
                title="Lesson: Filtering Rows Before Grouping (`WHERE` vs `HAVING`)",
                explanation="Apply selective conditions in `WHERE` first so aggregations scan fewer rows.",
                code_example="SELECT skill, COUNT(*) FROM assessments WHERE status = 'PASS' GROUP BY skill;",
            ),
            ConceptBlock(
                title="Lesson: Null-Safe Aggregations & Deterministic Ordering",
                explanation="Wrap nullable scores in `COALESCE(score, 0)` and finish queries with an explicit `ORDER BY`.",
                code_example="SELECT COALESCE(AVG(score), 0) FROM assessments ORDER BY skill ASC;",
            ),
        ]
    if env == "python_dataviz":
        return [
            ConceptBlock(
                title="Lesson: Choosing the Right Chart for the Question",
                explanation="Use `sns.barplot` / `ax.bar` for category comparisons, `sns.lineplot` for trends over time, `sns.histplot` for distributions, and `sns.heatmap` for correlation matrices.",
                code_example="sns.lineplot(data=df, x='date', y='revenue', ax=ax)",
            ),
            ConceptBlock(
                title="Lesson: Matplotlib Typography, Labels & Tight Layout",
                explanation="Every production chart must set a clear title, axis units (`xlabel`, `ylabel`), and call `plt.tight_layout()` so labels never overlap.",
                code_example="ax.set_title('Trend')\nax.set_xlabel('Day')\nax.set_ylabel('Latency (ms)')\nplt.tight_layout()",
            ),
            ConceptBlock(
                title="Lesson: Validating Empty/NaN Series Before Plotting",
                explanation="Raise `ValueError` on empty inputs and filter malformed numeric rows so dashboards never render blank or misleading plots.",
                code_example="if not values:\n    raise ValueError('No numeric points available to plot')",
            ),
        ]
    if env == "non_coding":
        return [
            ConceptBlock(
                title=f"Lesson: Stakeholder Mapping & Communication Cadence in {skill}",
                explanation=f"At {current}% -> {target}%, clarify decision owners, communicate risks early, and tailor updates to engineering vs business stakeholders.",
                code_example="",
            ),
            ConceptBlock(
                title="Lesson: Prioritization Under Competing Constraints",
                explanation="Score initiatives objectively by business impact, urgency, dependency risk, and team capacity instead of handling loudest requests first.",
                code_example="",
            ),
            ConceptBlock(
                title="Lesson: Defining Measurable Outcomes & Feedback Loops",
                explanation="Attach concrete leading/lagging metrics and scheduled retrospective checkpoints to every action plan.",
                code_example="",
            ),
        ]
    if env == "javascript":
        return [
            ConceptBlock(
                title=f"Lesson: Immutable Updates & Array Guards in {skill}",
                explanation="Never mutate arrays or state objects directly; check `Array.isArray(...)` and return shallow/deep copies.",
                code_example="const next = [...items, newItem];",
            ),
            ConceptBlock(
                title="Lesson: Try/Catch & Explicit Error Throwing in JS",
                explanation="Validate payload shapes early with `throw new Error(...)` and isolate per-item parsing inside `try/catch`.",
                code_example="if (!payload) throw new Error('Missing payload');",
            ),
        ]
    return []
