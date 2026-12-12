import asyncio
import dataclasses
import json
import unittest
from unittest import mock

import httpx

from app import llm as llm_module
from app.config import settings
from app.interview import TOPICS, evaluate
from app.llm import evaluate_answer, generate_question
from app.skills import (
    SKILLS,
    get_skill,
    parse_dimension_scores,
    reviewer_prompt_block,
    skill_catalog,
    skill_prompt_block,
)


class TestSkillCatalog(unittest.TestCase):
    def test_every_topic_has_a_skill(self):
        for topic in TOPICS:
            self.assertIn(topic, SKILLS, topic)

    def test_each_skill_is_complete(self):
        for topic, skill in SKILLS.items():
            with self.subTest(topic=topic):
                self.assertTrue(skill.round_name.endswith("Round"))
                self.assertGreaterEqual(len(skill.rubric_dimensions), 3)
                self.assertTrue(skill.focus_areas)
                self.assertTrue(skill.archetypes)
                self.assertTrue(skill.probes)
                self.assertTrue(skill.strong_signals)
                self.assertTrue(skill.weak_signals)
                for dimension in skill.rubric_dimensions:
                    self.assertTrue(dimension.name)
                    self.assertTrue(dimension.good_looks_like)

    def test_unknown_topic_uses_generic_skill(self):
        skill = get_skill("does-not-exist")
        self.assertEqual(skill.topic, "general")
        self.assertEqual(get_skill(None).topic, "general")

    def test_catalog_shape(self):
        catalog = skill_catalog()
        self.assertEqual(set(catalog["skills"]), set(TOPICS))
        self.assertIn("dimension_scores", catalog["reviewer"]["output_fields"])
        self.assertIn("improvement_plan", catalog["reviewer"]["output_fields"])
        self.assertIn("feedback", catalog["reviewer"]["output_fields"])


class TestPromptBlocks(unittest.TestCase):
    def test_question_prompt_block_mentions_round_and_dimensions(self):
        block = skill_prompt_block("dsa")
        self.assertIn("DSA / Coding Round", block)
        self.assertIn("Clarifying constraints", block)
        self.assertIn("Complexity Analysis", block)

    def test_reviewer_block_mentions_workflow_and_dimensions(self):
        block = reviewer_prompt_block("system_design")
        self.assertIn("Score each rubric dimension", block)
        self.assertIn("Requirements and Estimation", block)
        self.assertIn("Trade-off Reasoning", block)

    def test_parse_dimension_scores_clamps_and_filters(self):
        payload = {
            "dimension_scores": {
                "problem understanding": 4.6,
                "Algorithm Choice": 9,
                "Complexity Analysis": -2,
                "Not A Dimension": 5,
                "Communication": "high",
            }
        }
        scores = parse_dimension_scores(payload, "dsa")
        self.assertEqual(scores["Problem Understanding"], 5)
        self.assertEqual(scores["Algorithm Choice"], 5)
        self.assertEqual(scores["Complexity Analysis"], 0)
        self.assertNotIn("Not A Dimension", scores)
        self.assertNotIn("Communication", scores)


class TestHeuristicReview(unittest.TestCase):
    def test_evaluate_includes_feedback_fields(self):
        question = {"question_type": "descriptive", "answer": "ref", "options": []}
        result = evaluate(question, "a reasonably long spoken answer with several words in it for scoring", None, False, 0)
        self.assertTrue(result["feedback"])
        self.assertTrue(result["improvement_plan"])
        self.assertIn("dimension_scores", result)

    def test_skipped_review_has_feedback(self):
        question = {"question_type": "descriptive", "answer": "ref", "options": []}
        result = evaluate(question, "", None, True, 0)
        self.assertEqual(result["score"], 0)
        self.assertTrue(result["feedback"])


def _mock_client(handler):
    def fake_client(base_url):
        return httpx.AsyncClient(transport=httpx.MockTransport(handler))

    return fake_client


class TestSkillWiring(unittest.TestCase):
    def _custom_settings(self):
        return dataclasses.replace(settings, custom_api_base_url="http://custom.invalid/v1", custom_api_model="mock-model")

    def test_generate_question_prompt_contains_skill(self):
        seen = {}
        payload = {
            "prompt": "Explain how you would find duplicates in a large stream.",
            "options": [],
            "answer": "Use a hash set and discuss memory trade-offs.",
            "rubric": ["Problem Understanding"],
            "hints": ["What changes if the input doubles?"],
            "expected_concepts": ["hashing"],
        }

        def handler(request: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(request.content)
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

        async def run():
            with mock.patch.object(llm_module, "settings", self._custom_settings()), mock.patch.object(llm_module, "_http_client", _mock_client(handler)):
                return await generate_question("dsa", 3, "fast", "descriptive", "custom")

        _payload, generation = asyncio.run(run())
        self.assertEqual(generation.provider, "custom")
        prompt_text = " ".join(message.get("content", "") for message in seen["body"]["messages"])
        self.assertIn("DSA / Coding Round", prompt_text)
        self.assertIn("Clarifying constraints", prompt_text)

    def test_evaluate_answer_returns_reviewer_feedback(self):
        seen = {}
        review = {
            "score": 7,
            "dimension_scores": {"Problem Understanding": 4, "Algorithm Choice": 2, "Complexity Analysis": 1, "Correctness and Edge Cases": 2, "Communication": 3, "Invented": 5},
            "strengths": ["Restated the problem"],
            "weaknesses": ["No complexity claim"],
            "mistakes": ["Claimed constant time for a scan"],
            "improvement_plan": ["State complexity after the approach", "Dry run one example"],
            "model_answer_outline": ["Clarify constraints", "Give approach", "State complexity"],
            "feedback": "Clear start, but the algorithm reasoning is missing. Next time state the approach and its cost before details.",
            "recommendation": "State complexity after the approach",
            "summary": "Partial answer.",
        }

        def handler(request: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(request.content)
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(review)}}]})

        question = {"prompt": "Find duplicates.", "answer": "Hash set.", "rubric": ["Uses hashing"], "expected_concepts": ["hashing"], "topic": "dsa"}

        async def run():
            with mock.patch.object(llm_module, "settings", self._custom_settings()), mock.patch.object(llm_module, "_http_client", _mock_client(handler)):
                return await evaluate_answer(question, "I would scan and remember seen items.", "fast", "custom")

        result = asyncio.run(run())
        self.assertIsNotNone(result)
        self.assertEqual(result["score"], 5)
        self.assertEqual(result["dimension_scores"]["Problem Understanding"], 4)
        self.assertNotIn("Invented", result["dimension_scores"])
        self.assertEqual(result["mistakes"], ["Claimed constant time for a scan"])
        self.assertEqual(result["improvement_plan"][0], "State complexity after the approach")
        self.assertTrue(result["feedback"])
        prompt_text = " ".join(message.get("content", "") for message in seen["body"]["messages"])
        self.assertIn("Reviewer workflow", prompt_text)
        self.assertIn("Algorithm Choice", prompt_text)


if __name__ == "__main__":
    unittest.main()
