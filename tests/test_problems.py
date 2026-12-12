import asyncio
import dataclasses
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import db as db_module
from app.config import settings
from app.interview import create_interview, next_question, save_answer
from app.problem_bank import (
    DIFFICULTIES,
    PROBLEMS,
    get_problem,
    list_problems,
    load_problems,
    public_problem,
)
from app.runner import run_code


class TestProblemBank(unittest.TestCase):
    def test_bank_shape(self):
        slugs = [p["slug"] for p in PROBLEMS]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertGreaterEqual(len(PROBLEMS), 12)
        for level in DIFFICULTIES:
            self.assertGreaterEqual(sum(1 for p in PROBLEMS if p["difficulty"] == level), 4, level)

    def test_each_problem_is_complete(self):
        for problem in PROBLEMS:
            with self.subTest(slug=problem["slug"]):
                self.assertIn(problem["difficulty"], DIFFICULTIES)
                self.assertTrue(problem["examples"])
                self.assertTrue(problem["constraints"])
                self.assertIn("class Solution", problem["starter_code"])
                self.assertIn(problem["func_name"], problem["starter_code"])
                self.assertTrue(problem["solution"]["approach"])
                self.assertTrue(problem["solution"]["complexity"])
                compile(problem["solution"]["code"], "solution.py", "exec")
                self.assertGreater(len(problem["tests"]), int(problem.get("visible_tests", 2)))

    def test_reference_solutions_pass_all_tests(self):
        for problem in PROBLEMS:
            with self.subTest(slug=problem["slug"]):
                result = run_code(problem["solution"]["code"], problem, include_hidden=True)
                self.assertTrue(result["all_passed"], f"{problem['slug']}: {result}")

    def test_starter_code_does_not_pass(self):
        for problem in PROBLEMS:
            with self.subTest(slug=problem["slug"]):
                result = run_code(problem["starter_code"], problem, include_hidden=True)
                self.assertFalse(result["all_passed"], problem["slug"])

    def test_public_problem_hides_hidden_tests_and_solution(self):
        problem = get_problem("two-sum")
        public = public_problem(problem, include_solution=False)
        self.assertNotIn("solution", public)
        self.assertEqual(len(public["visible_tests"]), int(problem.get("visible_tests", 2)))
        self.assertLess(len(public["visible_tests"]), public["total_tests"])
        with_solution = public_problem(problem, include_solution=True)
        self.assertIn("code", with_solution["solution"])

    def test_filters(self):
        easy = list_problems(difficulty="Easy")
        self.assertTrue(easy and all(p["difficulty"] == "Easy" for p in easy))
        tagged = list_problems(tag="Binary Search")
        self.assertTrue(tagged and all("Binary Search" in p["tags"] for p in tagged))
        searched = list_problems(query="anagram")
        self.assertIn("valid-anagram", [p["slug"] for p in searched])

    def test_external_json_indexing(self):
        custom = {
            "slug": "custom-sum",
            "title": "Custom Sum",
            "difficulty": "Easy",
            "tags": ["Array"],
            "func_name": "sumAll",
            "description": "Return the sum.",
            "examples": [{"input": "nums = [1,2]", "output": "3"}],
            "constraints": ["1 <= len <= 10"],
            "starter_code": "class Solution:\n    def sumAll(self, nums):\n        return 0\n",
            "solution": {"approach": ["Sum the list."], "complexity": "O(n)", "code": "class Solution:\n    def sumAll(self, nums):\n        return sum(nums)\n"},
            "tests": [{"args": [[1, 2]], "expected": 3}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "problems.json"
            path.write_text(json.dumps([custom, {"slug": "broken"}]), encoding="utf-8")
            loaded = load_problems(extra_path=path)
        slugs = [p["slug"] for p in loaded]
        self.assertIn("custom-sum", slugs)
        self.assertNotIn("broken", slugs)
        self.assertIn("two-sum", slugs)


class TestRunner(unittest.TestCase):
    def test_syntax_error_is_reported_not_raised(self):
        problem = get_problem("two-sum")
        result = run_code("class Solution(:\n", problem, include_hidden=False)
        self.assertIn("SyntaxError", result["compile_error"])
        self.assertFalse(result["all_passed"])

    def test_timeout_is_reported(self):
        problem = get_problem("two-sum")
        code = "class Solution:\n    def twoSum(self, nums, target):\n        while True:\n            pass\n"
        result = run_code(code, problem, include_hidden=False, timeout_seconds=2)
        self.assertTrue(result["timed_out"])

    def test_partial_credit(self):
        problem = get_problem("contains-duplicate")
        code = "class Solution:\n    def containsDuplicate(self, nums):\n        return True\n"
        result = run_code(code, problem, include_hidden=True)
        self.assertGreater(result["passed_count"], 0)
        self.assertLess(result["passed_count"], result["total"])


class TestInterviewCoding(unittest.TestCase):
    def _patched_db(self):
        tmp = tempfile.TemporaryDirectory()
        db_path = Path(tmp.name) / "coding.sqlite3"
        replaced = dataclasses.replace(settings, database_path=db_path)
        return tmp, db_path, mock.patch.object(db_module, "settings", replaced)

    def test_dsa_round_reaches_coding_and_grades_code(self):
        tmp, db_path, patcher = self._patched_db()

        async def run():
            interview = await create_interview("fast", ["dsa"], 20, "fallback")
            question = None
            for _ in range(3):
                question = await next_question(interview["id"])
            return interview, question

        with patcher:
            db_module.init_db()
            interview, question = asyncio.run(run())
            self.assertEqual(question["question_type"], "coding")
            problem_payload = question["problem"]
            self.assertNotIn("solution", problem_payload)
            self.assertIn("starter_code", problem_payload)
            self.assertEqual(problem_payload["difficulty_label"], "Easy")
            problem = get_problem(problem_payload["problem_id"])

            async def submit(code):
                return await save_answer(interview["id"], "", None, code=code)

            starter_result = asyncio.run(submit(problem["starter_code"]))
            self.assertLess(starter_result["score"], 5)
            correct_result = asyncio.run(submit(problem["solution"]["code"]))
            self.assertEqual(correct_result["score"], 5)
            self.assertTrue(correct_result["dimension_scores"])
            conn = sqlite3.connect(db_path)
            row = conn.execute("SELECT transcript FROM answers ORDER BY created_at DESC LIMIT 1").fetchone()
            conn.close()
        tmp.cleanup()
        self.assertEqual(row[0], problem["solution"]["code"])


if __name__ == "__main__":
    unittest.main()
