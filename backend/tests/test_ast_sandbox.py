from app.services.sandbox import analyze_python_ast, run_code_sandbox


def test_ast_detects_valid_defensive_python():
    code = (
        "def safe_divide(a: float, b: float) -> float:\n"
        "    if b == 0:\n"
        "        raise ValueError('Division by zero')\n"
        "    return a / b\n"
    )
    report = analyze_python_ast(code)
    assert report.syntax_valid is True
    assert report.function_count == 1
    assert "safe_divide" in report.function_names
    assert report.has_error_handling is True
    assert report.has_edge_case_guards is True
    assert report.banned_constructs == []
    assert report.static_score >= 85.0


def test_ast_blocks_unsafe_imports_and_calls():
    code = "import os\ndef bad():\n    return eval('1+1')\n"
    res = run_code_sandbox("python", code, ["assert bad() == 2"])
    assert res.executed is False
    assert res.passed is False
    assert "import os" in res.ast_report.banned_constructs
    assert "eval()" in res.ast_report.banned_constructs


def test_sandbox_executes_and_verifies_tests():
    code = (
        "def add_positive(x, y):\n"
        "    if x < 0 or y < 0:\n"
        "        raise ValueError('negative')\n"
        "    return x + y\n"
    )
    tests = [
        "assert add_positive(2, 3) == 5",
        "try:\n    add_positive(-1, 2)\n    assert False\nexcept ValueError:\n    pass",
    ]
    res = run_code_sandbox("python", code, tests)
    assert res.executed is True
    assert res.passed is True
    assert res.passed_tests == 2
    assert res.total_tests == 2


def test_sandbox_enforces_timeout_on_infinite_loop():
    code = "def hang():\n    while True:\n        pass\n"
    res = run_code_sandbox("python", code, ["hang()"])
    assert res.passed is False
    assert "timed out" in res.stderr.lower()
