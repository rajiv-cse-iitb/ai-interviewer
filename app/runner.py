"""Compile and run candidate Python code against problem test cases.

Candidate code is written to a fresh temporary directory and executed with
an isolated interpreter, minimal environment, and a hard timeout. This is a
local practice runner for the candidate's own code, not a security sandbox
for untrusted code from other people.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_HARNESS_TEMPLATE = '''
import copy
import json
import traceback

__CANDIDATE_CODE__

_TESTS__ = __TESTS_JSON__
_FUNC_NAME__ = __FUNC_NAME_JSON__
_UNORDERED__ = __UNORDERED_JSON__
_VISIBLE_COUNT__ = __VISIBLE_COUNT__


def _normalize(value):
    if isinstance(value, tuple):
        return [_normalize(item) for item in value]
    return value


def _normalize_unordered(value):
    value = _normalize(value)
    if isinstance(value, list):
        inner = [sorted(item, key=repr) if isinstance(item, list) else item for item in value]
        return sorted(inner, key=repr)
    return value


def _equals(got, expected):
    got = _normalize_unordered(got) if _UNORDERED__ else _normalize(got)
    expected = _normalize_unordered(expected) if _UNORDERED__ else _normalize(expected)
    if isinstance(got, bool) or isinstance(expected, bool):
        return got is expected
    if isinstance(got, (int, float)) and isinstance(expected, (int, float)):
        return abs(float(got) - float(expected)) < 1e-6
    return got == expected


def _resolve():
    solution_cls = globals().get("Solution")
    if solution_cls is not None:
        instance = solution_cls()
        fn = getattr(instance, _FUNC_NAME__, None)
        if callable(fn):
            return fn
    fn = globals().get(_FUNC_NAME__)
    return fn


_results = []
_fn = _resolve()
for _index, _case in enumerate(_TESTS__):
    _visible = _index < _VISIBLE_COUNT__
    if _fn is None:
        _results.append({"index": _index, "args": _case["args"], "expected": _case["expected"] if _visible else None, "got": None, "passed": False, "error": "Entry point not found: define class Solution with method " + _FUNC_NAME__ + ", or a top-level function " + _FUNC_NAME__ + ".", "visible": _visible})
        continue
    try:
        _got = _fn(*copy.deepcopy(_case["args"]))
        _passed = _equals(_got, _case["expected"])
        _results.append({"index": _index, "args": _case["args"], "expected": _case["expected"] if _visible else None, "got": _got if _passed or _visible else None, "passed": bool(_passed), "error": "", "visible": _visible})
    except Exception:
        _results.append({"index": _index, "args": _case["args"], "expected": _case["expected"] if _visible else None, "got": None, "passed": False, "error": traceback.format_exc(limit=3).strip().splitlines()[-1], "visible": _visible})
print("__RESULTS__" + json.dumps(_results, default=str))
'''


def _build_harness(code: str, problem: dict, include_hidden: bool) -> str:
    visible_count = int(problem.get("visible_tests", 2))
    tests = problem["tests"] if include_hidden else problem["tests"][:visible_count]
    harness = _HARNESS_TEMPLATE.replace("__CANDIDATE_CODE__", code.rstrip())
    harness = harness.replace("__TESTS_JSON__", repr(tests))
    harness = harness.replace("__FUNC_NAME_JSON__", json.dumps(problem["func_name"]))
    harness = harness.replace("__UNORDERED_JSON__", "True" if problem.get("unordered") else "False")
    harness = harness.replace("__VISIBLE_COUNT__", str(visible_count))
    return harness


def run_code(code: str, problem: dict, include_hidden: bool = False, timeout_seconds: float = 10.0) -> dict:
    visible_count = int(problem.get("visible_tests", 2))
    selected = problem["tests"] if include_hidden else problem["tests"][:visible_count]
    empty = {"results": [], "passed_count": 0, "total": len(selected), "all_passed": False, "compile_error": "", "timed_out": False}
    if not (code or "").strip():
        empty["compile_error"] = "No code was submitted."
        return empty
    harness = _build_harness(code, problem, include_hidden)
    try:
        compile(harness, "solution.py", "exec")
    except SyntaxError as exc:
        empty["compile_error"] = f"SyntaxError: {exc.msg} (line {exc.lineno})"
        return empty
    with tempfile.TemporaryDirectory(prefix="ai-interviewer-run-") as tmp:
        script = Path(tmp) / "solution.py"
        script.write_text(harness, encoding="utf-8")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": tmp,
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        try:
            completed = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            empty["timed_out"] = True
            empty["compile_error"] = f"Time limit exceeded after {timeout_seconds:g} seconds."
            return empty
    results = []
    for line in (completed.stdout or "").splitlines():
        if line.startswith("__RESULTS__"):
            try:
                results = json.loads(line[len("__RESULTS__"):])
            except json.JSONDecodeError:
                results = []
    if not results:
        stderr_tail = (completed.stderr or "").strip().splitlines()[-3:]
        empty["compile_error"] = " | ".join(stderr_tail) or "The runner produced no results."
        return empty
    passed = sum(1 for row in results if row.get("passed"))
    return {
        "results": results,
        "passed_count": passed,
        "total": len(results),
        "all_passed": passed == len(results) and len(results) > 0,
        "compile_error": "",
        "timed_out": False,
    }
