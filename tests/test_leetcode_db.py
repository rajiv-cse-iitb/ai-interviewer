import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.build_leetcode_db import build_catalogue, snippet_func_name, starter_from_snapshot

ENTRY = {
    "problem_id": "1",
    "frontend_id": "1",
    "problem_slug": "two-sum",
    "title": "Two Sum",
    "difficulty": "Easy",
    "topics": ["Array", "Hash Table"],
    "description": "Given an array of integers nums and a target, return indices of two numbers that add up to target.",
    "examples": [{"example_num": 1, "example_text": "Input: nums = [2,7], target = 9\nOutput: [0,1]", "images": []}],
    "constraints": ["2 <= nums.length <= 10^4"],
    "hints": ["Use a hash map."],
    "follow_ups": [],
    "code_snippets": {"python3": "class Solution:\n    def twoSum(self, nums: List[int], target: int) -> List[int]:\n        "},
    "solution": "## Approach\nHash map.",
}


class TestLeetCodeDb(unittest.TestCase):
    def test_starter_stub_gets_body(self):
        starter = starter_from_snapshot(ENTRY)
        compile(starter, "starter.py", "exec")
        self.assertIn("pass", starter)
        self.assertEqual(snippet_func_name(ENTRY), "twoSum")

    def test_catalogue_builds_and_searches(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "catalogue.sqlite3"
            count = build_catalogue([ENTRY], db_path, "test-sha")
            self.assertEqual(count, 1)
            conn = sqlite3.connect(db_path)
            try:
                row = conn.execute(
                    "SELECT title, difficulty, starter_python3 FROM problems WHERE slug = 'two-sum'"
                ).fetchone()
                self.assertEqual(row[0], "Two Sum")
                self.assertEqual(row[1], "Easy")
                self.assertIn("pass", row[2])
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
