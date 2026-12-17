import ast
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from app.config import get_settings
from app.schemas import ASTReport, SandboxResult


BANNED_PYTHON_CALLS = {"eval", "exec", "__import__", "compile", "open", "input"}
BANNED_PYTHON_MODULES = {"os", "subprocess", "shutil", "socket", "ctypes", "pathlib", "http", "urllib"}


def analyze_python_ast(code: str) -> ASTReport:
    """Perform static AST inspection on Python candidate code."""
    if not code.strip():
        return ASTReport(
            language="python",
            syntax_valid=False,
            quality_notes=["No Python code submitted."],
            static_score=0.0,
        )

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return ASTReport(
            language="python",
            syntax_valid=False,
            quality_notes=[f"SyntaxError at line {exc.lineno}: {exc.msg}"],
            static_score=10.0,
        )

    func_names: list[str] = []
    complexity = 1
    has_error_handling = False
    has_edge_guards = False
    banned: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_names.append(node.name)
            # Check for early guard clauses (if/raise/return in first 4 statements)
            for stmt in node.body[:4]:
                if isinstance(stmt, ast.If):
                    has_edge_guards = True
        elif isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp)):
            complexity += 1
        elif isinstance(node, ast.ExceptHandler):
            complexity += 1
            has_error_handling = True
        elif isinstance(node, ast.Raise):
            has_error_handling = True
        elif isinstance(node, ast.Try):
            has_error_handling = True
        elif isinstance(node, ast.BoolOp):
            complexity += max(0, len(node.values) - 1)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in BANNED_PYTHON_MODULES:
                    banned.append(f"import {root_mod}")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_mod = node.module.split(".")[0]
            if root_mod in BANNED_PYTHON_MODULES:
                banned.append(f"from {root_mod} import ...")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in BANNED_PYTHON_CALLS:
                    banned.append(f"{node.func.id}()")
                if node.func.id in {"isinstance", "len"}:
                    has_edge_guards = True

    notes: list[str] = []
    score = 45.0
    if func_names:
        score += 20.0
        notes.append(f"Defined {len(func_names)} function(s): {', '.join(func_names)}.")
    else:
        notes.append("No top-level function definitions found.")

    if has_error_handling:
        score += 15.0
        notes.append("Includes explicit exception/error handling (try/except or raise).")
    else:
        notes.append("Missing explicit try/except or raise error handling.")

    if has_edge_guards:
        score += 15.0
        notes.append("Includes defensive boundary/type guard checks.")
    else:
        notes.append("No explicit edge-case or null/empty guard clauses detected.")

    if complexity <= 10:
        score += 5.0
    else:
        score -= 10.0
        notes.append(f"High cyclomatic complexity ({complexity}); consider decomposing.")

    if banned:
        score = max(0.0, score - 50.0)
        notes.append(f"Blocked unsafe construct(s): {', '.join(sorted(set(banned)))}.")

    return ASTReport(
        language="python",
        syntax_valid=True,
        function_count=len(func_names),
        function_names=func_names,
        cyclomatic_complexity=complexity,
        has_error_handling=has_error_handling,
        has_edge_case_guards=has_edge_guards,
        banned_constructs=sorted(set(banned)),
        quality_notes=notes,
        static_score=round(min(100.0, max(0.0, score)), 1),
    )


def analyze_js_static(code: str) -> ASTReport:
    """Lightweight static analysis for JavaScript code."""
    if not code.strip():
        return ASTReport(
            language="javascript",
            syntax_valid=False,
            quality_notes=["No JavaScript code submitted."],
            static_score=0.0,
        )

    banned = []
    for pattern in ["child_process", "require('fs')", 'require("fs")', "eval(", "process.exit"]:
        if pattern in code:
            banned.append(pattern)

    func_matches = re.findall(r"(?:function\s+([a-zA-Z0-9_]+)|const\s+([a-zA-Z0-9_]+)\s*=\s*(?:async\s*)?\()", code)
    func_names = [a or b for a, b in func_matches if (a or b)]
    has_error_handling = ("try" in code and "catch" in code) or ("throw " in code)
    has_edge_guards = bool(re.search(r"if\s*\(", code))
    branches = len(re.findall(r"\b(if|else if|for|while|catch|\?\s*:)\b", code))
    complexity = 1 + branches

    notes = []
    score = 45.0
    if func_names:
        score += 20.0
        notes.append(f"Detected JS function(s): {', '.join(func_names)}.")
    if has_error_handling:
        score += 15.0
        notes.append("Includes try/catch or throw error handling.")
    else:
        notes.append("Missing try/catch or throw error handling.")
    if has_edge_guards:
        score += 15.0
        notes.append("Includes conditional boundary checks.")
    if complexity <= 10:
        score += 5.0
    if banned:
        score = max(0.0, score - 50.0)
        notes.append(f"Blocked unsafe construct(s): {', '.join(banned)}.")

    return ASTReport(
        language="javascript",
        syntax_valid=True,
        function_count=len(func_names),
        function_names=func_names,
        cyclomatic_complexity=complexity,
        has_error_handling=has_error_handling,
        has_edge_case_guards=has_edge_guards,
        banned_constructs=banned,
        quality_notes=notes,
        static_score=round(min(100.0, max(0.0, score)), 1),
    )


def analyze_java_static(code: str) -> ASTReport:
    """Static inspection for Java candidate code."""
    if not code.strip():
        return ASTReport(
            language="java",
            syntax_valid=False,
            quality_notes=["No Java code submitted."],
            static_score=0.0,
        )

    banned = []
    for pattern in ["Runtime.getRuntime", "ProcessBuilder", "System.exit", "Files.delete"]:
        if pattern in code:
            banned.append(pattern)

    has_class = bool(re.search(r"\bclass\s+[A-Za-z0-9_]+", code))
    method_matches = re.findall(
        r"\b(?:public|private|protected)?\s*(?:static\s+)?[A-Za-z0-9_<>\[\], ?]+\s+([a-zA-Z0-9_]+)\s*\([^;]*\)\s*\{",
        code,
    )
    func_names = [m for m in method_matches if m not in {"if", "for", "while", "switch", "catch"}]
    has_error_handling = ("try" in code and "catch" in code) or ("throw new" in code) or ("throws " in code)
    has_edge_guards = bool(re.search(r"\bif\s*\(", code))
    branches = len(re.findall(r"\b(if|else if|for|while|catch|case)\b", code))
    complexity = 1 + branches

    notes = []
    score = 45.0
    if has_class and func_names:
        score += 20.0
        notes.append(f"Detected Java method(s): {', '.join(func_names)}.")
    elif not has_class:
        notes.append("Expected a Java class definition (e.g., public class Solution).")
    if has_error_handling:
        score += 15.0
        notes.append("Includes explicit Java exception handling (try/catch or throw).")
    else:
        notes.append("Missing explicit try/catch or throw IllegalArgumentException.")
    if has_edge_guards:
        score += 15.0
        notes.append("Includes conditional null/boundary guard checks.")
    else:
        notes.append("No explicit boundary or null guard checks detected.")
    if complexity <= 12:
        score += 5.0
    if banned:
        score = max(0.0, score - 50.0)
        notes.append(f"Blocked unsafe construct(s): {', '.join(banned)}.")

    return ASTReport(
        language="java",
        syntax_valid=has_class,
        function_count=len(func_names),
        function_names=func_names,
        cyclomatic_complexity=complexity,
        has_error_handling=has_error_handling,
        has_edge_case_guards=has_edge_guards,
        banned_constructs=banned,
        quality_notes=notes,
        static_score=round(min(100.0, max(0.0, score)), 1),
    )


def analyze_git_static(code: str) -> ASTReport:
    """Static inspection for Git & GitHub CLI command workflows."""
    lines = [ln.strip() for ln in code.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        return ASTReport(
            language="git",
            syntax_valid=False,
            quality_notes=["No Git commands submitted."],
            static_score=0.0,
        )

    lowered = "\n".join(lines).lower()
    banned = []
    for dangerous in ["git push --force origin main", "git push -f origin main", "rm -rf", "git reset --hard"]:
        if dangerous in lowered:
            banned.append(dangerous)

    git_cmds = [ln for ln in lines if ln.lower().startswith("git ") or ln.lower().startswith("gh ")]
    has_branch = any(k in lowered for k in ["checkout -b", "switch -c", "branch "])
    has_commit = "git commit" in lowered
    has_safe_sync = any(k in lowered for k in ["git fetch", "git pull --rebase", "git rebase", "git status", "git diff", "--force-with-lease"])

    notes = [f"Detected {len(git_cmds)} Git/GitHub CLI command(s)."]
    score = 45.0
    if len(git_cmds) >= 3:
        score += 20.0
    if has_safe_sync:
        score += 15.0
        notes.append("Includes safe sync/inspection before pushing changes.")
    else:
        notes.append("Missing safe sync/status inspection (e.g. git fetch / git rebase / git status).")
    if has_branch and has_commit:
        score += 15.0
        notes.append("Uses isolated feature branching and structured commit workflow.")
    else:
        notes.append("Missing explicit feature branch creation or commit step.")
    if not banned:
        score += 5.0
    else:
        score = max(0.0, score - 45.0)
        notes.append(f"Blocked unsafe command(s): {', '.join(banned)}.")

    return ASTReport(
        language="git",
        syntax_valid=len(git_cmds) > 0,
        function_count=len(git_cmds),
        function_names=[c.split()[1] if len(c.split()) > 1 else c for c in git_cmds[:5]],
        cyclomatic_complexity=max(1, len(git_cmds)),
        has_error_handling=has_safe_sync,
        has_edge_case_guards=has_branch and not banned,
        banned_constructs=banned,
        quality_notes=notes,
        static_score=round(min(100.0, max(0.0, score)), 1),
    )


def analyze_sql_static(code: str) -> ASTReport:
    """Static inspection for SQL queries."""
    cleaned = code.strip()
    if not cleaned:
        return ASTReport(
            language="sql",
            syntax_valid=False,
            quality_notes=["No SQL query submitted."],
            static_score=0.0,
        )

    low = cleaned.lower()
    banned = [kw.strip() for kw in ["drop table", "drop database", "truncate ", "alter table"] if kw in low]
    has_select = "select " in low and "from " in low
    has_filter_or_agg = any(k in low for k in ["where ", "group by ", "having ", "join "])
    has_null_or_order = any(k in low for k in ["coalesce(", "ifnull(", "is not null", "order by ", "limit "])

    notes = []
    score = 45.0
    if has_select:
        score += 20.0
        notes.append("Valid SELECT ... FROM structure detected.")
    if has_filter_or_agg:
        score += 15.0
        notes.append("Includes relational filtering/grouping/join clauses.")
    else:
        notes.append("Missing WHERE/JOIN/GROUP BY refinement.")
    if has_null_or_order:
        score += 15.0
        notes.append("Includes null-safety (COALESCE/IS NOT NULL) or deterministic ORDER BY.")
    else:
        notes.append("Consider deterministic ORDER BY and NULL handling (COALESCE).")
    score += 5.0
    if banned:
        score = max(0.0, score - 50.0)
        notes.append(f"Blocked destructive SQL: {', '.join(banned)}.")

    return ASTReport(
        language="sql",
        syntax_valid=has_select,
        function_count=1 if has_select else 0,
        function_names=["SQL_QUERY"] if has_select else [],
        cyclomatic_complexity=1 + sum(1 for k in ["where", "join", "group by", "having", "case"] if k in low),
        has_error_handling=has_null_or_order,
        has_edge_case_guards=has_filter_or_agg,
        banned_constructs=banned,
        quality_notes=notes,
        static_score=round(min(100.0, max(0.0, score)), 1),
    )


DATAVIZ_SHIM = '''
if "matplotlib" in USER_CODE_TEXT or "seaborn" in USER_CODE_TEXT:
    import sys, types
    try:
        import matplotlib.pyplot as _real_plt  # noqa: F401
    except ImportError:
        class _FakeAxis:
            def __init__(self):
                self.title = ""
                self.xlabel = ""
                self.ylabel = ""
                self.series = []
                self.grid_enabled = False
            def set_title(self, t, **kw): self.title = str(t)
            def set_xlabel(self, l, **kw): self.xlabel = str(l)
            def set_ylabel(self, l, **kw): self.ylabel = str(l)
            def plot(self, x, y=None, **kw): self.series.append(("plot", list(x), list(y) if y is not None else [], kw)); return []
            def bar(self, x, h, **kw): self.series.append(("bar", list(x), list(h), kw)); return []
            def barh(self, y, w, **kw): self.series.append(("barh", list(y), list(w), kw)); return []
            def scatter(self, x, y, **kw): self.series.append(("scatter", list(x), list(y), kw)); return []
            def hist(self, x, **kw): self.series.append(("hist", list(x), [], kw)); return []
            def legend(self, *a, **kw): pass
            def grid(self, b=True, **kw): self.grid_enabled = bool(b)
            def get_title(self): return self.title
            def get_xlabel(self): return self.xlabel
            def get_ylabel(self): return self.ylabel
        class _FakeFigure:
            def __init__(self):
                self.axes = [_FakeAxis()]
                self.saved_paths = []
            def tight_layout(self): pass
            def savefig(self, path, **kw): self.saved_paths.append(str(path))
        _active_fig = [None]
        class _FakePyplot(types.ModuleType):
            def __init__(self): super().__init__("matplotlib.pyplot")
            def subplots(self, *a, **kw):
                fig = _FakeFigure()
                _active_fig[0] = fig
                return fig, fig.axes[0]
            def figure(self, *a, **kw):
                fig = _FakeFigure()
                _active_fig[0] = fig
                return fig
            def gca(self):
                if _active_fig[0] is None: self.figure()
                return _active_fig[0].axes[0]
            def title(self, t, **kw): self.gca().set_title(t)
            def xlabel(self, l, **kw): self.gca().set_xlabel(l)
            def ylabel(self, l, **kw): self.gca().set_ylabel(l)
            def plot(self, *a, **kw): return self.gca().plot(*a, **kw)
            def bar(self, *a, **kw): return self.gca().bar(*a, **kw)
            def hist(self, *a, **kw): return self.gca().hist(*a, **kw)
            def scatter(self, *a, **kw): return self.gca().scatter(*a, **kw)
            def legend(self, *a, **kw): pass
            def tight_layout(self): pass
            def savefig(self, path, **kw):
                if _active_fig[0]: _active_fig[0].savefig(path, **kw)
            def close(self, fig=None): pass
            def show(self): pass
        _mpl = types.ModuleType("matplotlib")
        _mpl.use = lambda *a, **kw: None
        _plt = _FakePyplot()
        _mpl.pyplot = _plt
        sys.modules["matplotlib"] = _mpl
        sys.modules["matplotlib.pyplot"] = _plt
    try:
        import seaborn as _real_sns  # noqa: F401
    except ImportError:
        _sns = types.ModuleType("seaborn")
        def _sns_set_theme(*a, **kw): pass
        def _sns_plot(kind, data=None, x=None, y=None, ax=None, **kw):
            import matplotlib.pyplot as plt
            target_ax = ax or plt.gca()
            xs = data[x] if (isinstance(data, dict) and x in data) else (list(x) if x is not None else [])
            ys = data[y] if (isinstance(data, dict) and y in data) else (list(y) if y is not None else [])
            target_ax.series.append((f"sns.{kind}", list(xs), list(ys), kw))
            return target_ax
        _sns.set_theme = _sns_set_theme
        _sns.barplot = lambda **kw: _sns_plot("barplot", **kw)
        _sns.lineplot = lambda **kw: _sns_plot("lineplot", **kw)
        _sns.scatterplot = lambda **kw: _sns_plot("scatterplot", **kw)
        _sns.histplot = lambda **kw: _sns_plot("histplot", **kw)
        _sns.heatmap = lambda data=None, ax=None, **kw: _sns_plot("heatmap", data=None, x=list(data) if isinstance(data, list) else [], ax=ax, **kw)
        sys.modules["seaborn"] = _sns
'''


def run_code_sandbox(language: str, code: str, test_cases: list[str] | None = None) -> SandboxResult:
    """Execute or validate skill-appropriate code safely in an isolated sandbox."""
    settings = get_settings()
    timeout_sec = settings.sandbox_timeout_seconds
    tests = test_cases or []
    lang = (language or "python").lower()

    if lang == "non_coding":
        return SandboxResult(
            executed=True,
            passed=True,
            passed_tests=0,
            total_tests=0,
            stdout="Non-coding skill — scenario and conceptual evaluation active (no code required).",
            ast_report=ASTReport(
                language="non_coding",
                syntax_valid=True,
                has_error_handling=True,
                has_edge_case_guards=True,
                quality_notes=["Conceptual & scenario skill — coding check waived."],
                static_score=100.0,
            ),
        )

    if lang == "javascript":
        ast_report = analyze_js_static(code)
        if not code.strip() or ast_report.banned_constructs:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="Execution blocked by static policy or empty code.",
                ast_report=ast_report,
            )
        return _execute_js_subprocess(code, tests, timeout_sec, ast_report)

    if lang == "java":
        ast_report = analyze_java_static(code)
        if not code.strip() or not ast_report.syntax_valid or ast_report.banned_constructs:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="; ".join(ast_report.quality_notes) or "Invalid Java code.",
                ast_report=ast_report,
            )
        return _execute_java_subprocess(code, tests, timeout_sec, ast_report)

    if lang == "git":
        ast_report = analyze_git_static(code)
        if not code.strip() or ast_report.banned_constructs:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="; ".join(ast_report.quality_notes) or "Git commands blocked or empty.",
                ast_report=ast_report,
            )
        return _execute_git_validation(code, tests, timeout_sec, ast_report)

    if lang == "sql":
        ast_report = analyze_sql_static(code)
        if not code.strip() or not ast_report.syntax_valid or ast_report.banned_constructs:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="; ".join(ast_report.quality_notes) or "Invalid SQL query.",
                ast_report=ast_report,
            )
        return _execute_sql_subprocess(code, tests, timeout_sec, ast_report)

    # Default: Python (supports standard Python + matplotlib/seaborn/pyplot)
    ast_report = analyze_python_ast(code)
    if not ast_report.syntax_valid or ast_report.banned_constructs:
        return SandboxResult(
            executed=False,
            passed=False,
            passed_tests=0,
            total_tests=len(tests),
            stderr="; ".join(ast_report.quality_notes),
            ast_report=ast_report,
        )

    return _execute_python_subprocess(code, tests, timeout_sec, ast_report)


def _execute_python_subprocess(
    code: str, tests: list[str], timeout_sec: int, ast_report: ASTReport
) -> SandboxResult:
    # Build isolated test harness script
    harness_lines = [
        "import json",
        f"USER_CODE_TEXT = {code!r}",
    ]
    if "matplotlib" in code or "seaborn" in code:
        harness_lines.append(DATAVIZ_SHIM)
    harness_lines.extend([
        code,
        "",
        "__passed = 0",
        "__errors = []",
    ])
    for idx, tc in enumerate(tests):
        indented = "\n".join(f"    {line}" for line in tc.splitlines())
        harness_lines.append("try:")
        harness_lines.append(indented)
        harness_lines.append("    __passed += 1")
        harness_lines.append("except Exception as __e:")
        harness_lines.append(f"    __errors.append(f'Test {idx + 1}: {{type(__e).__name__}}: {{__e}}')")
    harness_lines.append("print('__SANDBOX_SUMMARY__' + json.dumps({'passed': __passed, 'errors': __errors}))")
    script = "\n".join(harness_lines)

    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = Path(tmpdir) / "runner.py"
        script_path.write_text(script, encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(script_path)],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
        except subprocess.TimeoutExpired:
            return SandboxResult(
                executed=True,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr=f"Execution timed out after {timeout_sec}s (possible infinite loop).",
                runtime_ms=timeout_sec * 1000,
                ast_report=ast_report,
            )

    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    passed_tests = 0
    clean_stdout_lines = []
    for line in stdout.splitlines():
        if line.startswith("__SANDBOX_SUMMARY__"):
            import json
            summary = json.loads(line.replace("__SANDBOX_SUMMARY__", "", 1))
            passed_tests = int(summary.get("passed", 0))
            errs = summary.get("errors", [])
            if errs:
                stderr = (stderr + "\n" + "\n".join(errs)).strip()
        else:
            clean_stdout_lines.append(line)

    if len(tests) == 0:
        passed = proc.returncode == 0
    else:
        passed = proc.returncode == 0 and passed_tests == len(tests)

    return SandboxResult(
        executed=True,
        passed=passed,
        passed_tests=passed_tests,
        total_tests=len(tests),
        stdout="\n".join(clean_stdout_lines).strip(),
        stderr=stderr.strip(),
        runtime_ms=elapsed_ms,
        ast_report=ast_report,
    )


def _execute_js_subprocess(
    code: str, tests: list[str], timeout_sec: int, ast_report: ASTReport
) -> SandboxResult:
    harness = [
        "const assert = require('assert');",
        code,
        "let __passed = 0;",
        "const __errors = [];",
    ]
    for idx, tc in enumerate(tests):
        harness.append("try {")
        harness.append(tc)
        harness.append("  __passed += 1;")
        harness.append("} catch (err) {")
        harness.append(f"  __errors.push('Test {idx + 1}: ' + err.message);")
        harness.append("}")
    harness.append("console.log('__SANDBOX_SUMMARY__' + JSON.stringify({ passed: __passed, errors: __errors }));")
    script = "\n".join(harness)

    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = Path(tmpdir) / "runner.js"
        script_path.write_text(script, encoding="utf-8")
        try:
            proc = subprocess.run(
                ["node", str(script_path)],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
        except FileNotFoundError:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="Node.js runtime not available on host.",
                ast_report=ast_report,
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(
                executed=True,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr=f"JS execution timed out after {timeout_sec}s.",
                runtime_ms=timeout_sec * 1000,
                ast_report=ast_report,
            )

    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    passed_tests = 0
    clean_lines = []
    for line in stdout.splitlines():
        if line.startswith("__SANDBOX_SUMMARY__"):
            import json
            summary = json.loads(line.replace("__SANDBOX_SUMMARY__", "", 1))
            passed_tests = int(summary.get("passed", 0))
            errs = summary.get("errors", [])
            if errs:
                stderr = (stderr + "\n" + "\n".join(errs)).strip()
        else:
            clean_lines.append(line)

    passed = proc.returncode == 0 and (len(tests) == 0 or passed_tests == len(tests))
    return SandboxResult(
        executed=True,
        passed=passed,
        passed_tests=passed_tests,
        total_tests=len(tests),
        stdout="\n".join(clean_lines).strip(),
        stderr=stderr.strip(),
        runtime_ms=elapsed_ms,
        ast_report=ast_report,
    )


def _execute_java_subprocess(
    code: str, tests: list[str], timeout_sec: int, ast_report: ASTReport
) -> SandboxResult:
    """Compile and execute Java code (Solution.java) in an isolated temp directory."""
    start = time.perf_counter()
    test_blocks = []
    for idx, tc in enumerate(tests):
        indented = "\n            ".join(tc.splitlines())
        test_blocks.append(
            f"        try {{\n            {indented}\n            __passed++;\n"
            f"        }} catch (Throwable __e) {{\n"
            f"            __errors.add(\"Test {idx + 1}: \" + __e.getClass().getSimpleName() + \": \" + __e.getMessage());\n"
            f"        }}"
        )

    runner_src = (
        "import java.util.*;\n\n"
        "public class TestRunner {\n"
        "    public static void main(String[] args) {\n"
        "        int __passed = 0;\n"
        "        List<String> __errors = new ArrayList<>();\n"
        + "\n".join(test_blocks)
        + "\n        System.out.println(\"__JAVA_PASSED__=\" + __passed);\n"
        "        for (String err : __errors) {\n"
        "            System.out.println(\"__JAVA_ERR__=\" + err);\n"
        "        }\n"
        "    }\n"
        "}\n"
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "Solution.java").write_text(code, encoding="utf-8")
        (tmp_path / "TestRunner.java").write_text(runner_src, encoding="utf-8")

        try:
            comp = subprocess.run(
                ["javac", "Solution.java", "TestRunner.java"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=max(timeout_sec + 6, 10),
            )
        except FileNotFoundError:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="Java compiler (javac) not found on host.",
                ast_report=ast_report,
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr="Java compilation timed out.",
                ast_report=ast_report,
            )

        if comp.returncode != 0:
            return SandboxResult(
                executed=False,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr=(comp.stderr or comp.stdout or "Java compilation error").strip(),
                runtime_ms=int((time.perf_counter() - start) * 1000),
                ast_report=ASTReport(**{**ast_report.model_dump(), "syntax_valid": False}),
            )

        try:
            proc = subprocess.run(
                ["java", "-cp", tmpdir, "TestRunner"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=max(timeout_sec + 2, 6),
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(
                executed=True,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr=f"Java execution timed out after {timeout_sec}s.",
                runtime_ms=timeout_sec * 1000,
                ast_report=ast_report,
            )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    passed_tests = 0
    errors: list[str] = []
    clean_out: list[str] = []
    for line in (proc.stdout or "").splitlines():
        if line.startswith("__JAVA_PASSED__="):
            try:
                passed_tests = int(line.split("=", 1)[1].strip())
            except ValueError:
                pass
        elif line.startswith("__JAVA_ERR__="):
            errors.append(line.split("=", 1)[1].strip())
        else:
            clean_out.append(line)

    stderr_combined = "\n".join(filter(None, [proc.stderr.strip(), *errors])).strip()
    passed = proc.returncode == 0 and (len(tests) == 0 or passed_tests == len(tests))
    return SandboxResult(
        executed=True,
        passed=passed,
        passed_tests=passed_tests,
        total_tests=len(tests),
        stdout="\n".join(clean_out).strip(),
        stderr=stderr_combined,
        runtime_ms=elapsed_ms,
        ast_report=ast_report,
    )


def _execute_git_validation(
    code: str, tests: list[str], timeout_sec: int, ast_report: ASTReport
) -> SandboxResult:
    """Validate Git & GitHub CLI workflow commands in an isolated script runner."""
    commands = [
        ln.strip()
        for ln in code.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    harness_lines = [
        "import json",
        f"commands = {[c.lower() for c in commands]!r}",
        f"raw_commands = {commands!r}",
        "joined = '\\n'.join(commands)",
        "raw_joined = '\\n'.join(raw_commands)",
        "__passed = 0",
        "__errors = []",
    ]
    for idx, tc in enumerate(tests):
        indented = "\n".join(f"    {line}" for line in tc.splitlines())
        harness_lines.append("try:")
        harness_lines.append(indented)
        harness_lines.append("    __passed += 1")
        harness_lines.append("except Exception as __e:")
        harness_lines.append(f"    __errors.append(f'Check {idx + 1}: {{__e}}')")
    harness_lines.append("print('__SANDBOX_SUMMARY__' + json.dumps({'passed': __passed, 'errors': __errors}))")

    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = Path(tmpdir) / "git_check.py"
        script_path.write_text("\n".join(harness_lines), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-I", str(script_path)],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    passed_tests = 0
    stderr = proc.stderr or ""
    for line in (proc.stdout or "").splitlines():
        if line.startswith("__SANDBOX_SUMMARY__"):
            import json
            summary = json.loads(line.replace("__SANDBOX_SUMMARY__", "", 1))
            passed_tests = int(summary.get("passed", 0))
            errs = summary.get("errors", [])
            if errs:
                stderr = (stderr + "\n" + "\n".join(errs)).strip()

    passed = proc.returncode == 0 and (len(tests) == 0 or passed_tests == len(tests))
    return SandboxResult(
        executed=True,
        passed=passed,
        passed_tests=passed_tests,
        total_tests=len(tests),
        stdout=f"Validated {len(commands)} Git/GitHub CLI command(s).",
        stderr=stderr.strip(),
        runtime_ms=elapsed_ms,
        ast_report=ast_report,
    )


def _execute_sql_subprocess(
    code: str, tests: list[str], timeout_sec: int, ast_report: ASTReport
) -> SandboxResult:
    """Execute SQL query against an isolated in-memory SQLite database harness."""
    harness_lines = [
        "import json, sqlite3",
        f"USER_SQL = {code!r}",
        "__passed = 0",
        "__errors = []",
    ]
    for idx, tc in enumerate(tests):
        indented = "\n".join(f"    {line}" for line in tc.splitlines())
        harness_lines.append("try:")
        harness_lines.append(indented)
        harness_lines.append("    __passed += 1")
        harness_lines.append("except Exception as __e:")
        harness_lines.append(f"    __errors.append(f'Test {idx + 1}: {{type(__e).__name__}}: {{__e}}')")
    harness_lines.append("print('__SANDBOX_SUMMARY__' + json.dumps({'passed': __passed, 'errors': __errors}))")

    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = Path(tmpdir) / "sql_check.py"
        script_path.write_text("\n".join(harness_lines), encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(script_path)],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(
                executed=True,
                passed=False,
                passed_tests=0,
                total_tests=len(tests),
                stderr=f"SQL execution timed out after {timeout_sec}s.",
                runtime_ms=timeout_sec * 1000,
                ast_report=ast_report,
            )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    passed_tests = 0
    stderr = proc.stderr or ""
    for line in (proc.stdout or "").splitlines():
        if line.startswith("__SANDBOX_SUMMARY__"):
            import json
            summary = json.loads(line.replace("__SANDBOX_SUMMARY__", "", 1))
            passed_tests = int(summary.get("passed", 0))
            errs = summary.get("errors", [])
            if errs:
                stderr = (stderr + "\n" + "\n".join(errs)).strip()

    passed = proc.returncode == 0 and (len(tests) == 0 or passed_tests == len(tests))
    return SandboxResult(
        executed=True,
        passed=passed,
        passed_tests=passed_tests,
        total_tests=len(tests),
        stdout="Executed SQL query in isolated SQLite sandbox.",
        stderr=stderr.strip(),
        runtime_ms=elapsed_ms,
        ast_report=ast_report,
    )
