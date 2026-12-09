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


def run_code_sandbox(language: str, code: str, test_cases: list[str] | None = None) -> SandboxResult:
    """Execute Python or JavaScript code safely in an isolated subprocess with timeout."""
    settings = get_settings()
    timeout_sec = settings.sandbox_timeout_seconds
    tests = test_cases or []

    if language == "javascript":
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

    # Default: Python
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
        code,
        "",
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
