import asyncio
import dataclasses
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import httpx

from app import db as db_module
from app import llm as llm_module
from app.config import settings
from app.llm import (
    CustomApiProvider,
    activate_llama_model,
    clear_active_llama_model,
    discover_gguf_models,
    extract_json,
    fallback_question,
    generate_question,
    model_for,
    normalize_question,
    openai_chat_url,
    resolve_llama_model,
    resolve_provider,
)


MCQ_PAYLOAD = {
    "prompt": "Which cache eviction policy was used?",
    "options": ["Alpha", "Beta", "Gamma", "Delta"],
    "answer": "B",
    "rubric": ["Names the policy"],
    "hints": ["Think about recency"],
    "expected_concepts": ["caching"],
}


class TestExtractJson(unittest.TestCase):
    def test_plain_and_fenced(self):
        self.assertEqual(extract_json('{"a": 1}'), {"a": 1})
        self.assertEqual(extract_json('```json\n{"a": 1}\n```'), {"a": 1})

    def test_prose_wrapped(self):
        self.assertEqual(extract_json('Here is the result: {"a": 2} done.'), {"a": 2})

    def test_invalid_and_non_dict(self):
        self.assertIsNone(extract_json("not json at all"))
        self.assertIsNone(extract_json("[1, 2, 3]"))
        self.assertIsNone(extract_json(""))


class TestNormalizeQuestion(unittest.TestCase):
    def test_mcq_letter_answer_maps_to_option(self):
        normalized = normalize_question(MCQ_PAYLOAD, "dsa", "mcq")
        self.assertIsNotNone(normalized)
        self.assertEqual(normalized["answer"], "Beta")

    def test_mcq_digit_answer_maps_to_option(self):
        payload = dict(MCQ_PAYLOAD, answer="2")
        normalized = normalize_question(payload, "dsa", "mcq")
        self.assertEqual(normalized["answer"], "Gamma")

    def test_mcq_unmappable_answer_rejected(self):
        payload = dict(MCQ_PAYLOAD, answer="Zeta")
        self.assertIsNone(normalize_question(payload, "dsa", "mcq"))

    def test_descriptive_clears_options(self):
        normalized = normalize_question(MCQ_PAYLOAD, "dsa", "descriptive")
        self.assertEqual(normalized["options"], [])

    def test_fill_blank_gets_blank_marker(self):
        normalized = normalize_question({"prompt": "What completes the design?", "answer": "constraints"}, "system_design", "fill_blank")
        self.assertIn("_____", normalized["prompt"])


class TestProviderResolution(unittest.TestCase):
    def test_aliases_and_unknown(self):
        self.assertEqual(resolve_provider("lfm3"), "lfm3-llamacpp")
        self.assertEqual(resolve_provider("llama-server"), "lfm3-llamacpp")
        self.assertEqual(resolve_provider("openai"), "custom")
        self.assertEqual(resolve_provider("nonsense"), "fallback")

    def test_openai_chat_url(self):
        self.assertEqual(openai_chat_url("http://127.0.0.1:8080"), "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(openai_chat_url("http://127.0.0.1:8080/v1"), "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(openai_chat_url("https://api.example.com/v1/chat/completions"), "https://api.example.com/v1/chat/completions")

    def test_model_for_custom_and_fallback(self):
        replaced = dataclasses.replace(
            settings,
            custom_api_model="base-model",
            custom_api_fast_model="fast-model",
            custom_api_quality_model="quality-model",
        )
        with mock.patch.object(llm_module, "settings", replaced):
            self.assertEqual(model_for("custom", "fast"), "fast-model")
            self.assertEqual(model_for("custom", "quality"), "quality-model")
            self.assertEqual(model_for("fallback", "fast"), "deterministic-local")
            self.assertTrue(model_for("lfm3-llamacpp", "fast").endswith("LFM3-1.7B-Q4_K_M.gguf"))


class TestGenerateQuestion(unittest.TestCase):
    def test_fallback_provider(self):
        payload, generation = asyncio.run(generate_question("dsa", 3, "fast", "mcq", "fallback"))
        self.assertEqual(generation.provider, "fallback")
        self.assertEqual(payload["answer"], "It is chosen based on constraints and expected behavior")

    def test_custom_provider_with_mock_transport(self):
        replaced = dataclasses.replace(settings, custom_api_base_url="http://custom.invalid/v1", custom_api_model="mock-model")
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            seen["body"] = json.loads(request.content)
            seen["auth"] = request.headers.get("authorization")
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(MCQ_PAYLOAD)}}]})

        def fake_client(base_url):
            return httpx.AsyncClient(transport=httpx.MockTransport(handler))

        async def run():
            with mock.patch.object(llm_module, "settings", replaced), mock.patch.object(llm_module, "_http_client", fake_client):
                return await generate_question("dsa", 3, "fast", "mcq", "custom")

        payload, generation = asyncio.run(run())
        self.assertEqual(generation.provider, "custom")
        self.assertEqual(generation.model, "mock-model")
        self.assertEqual(payload["answer"], "Beta")
        self.assertEqual(seen["url"], "http://custom.invalid/v1/chat/completions")
        self.assertEqual(seen["body"]["model"], "mock-model")

    def test_custom_provider_without_config_falls_back(self):
        replaced = dataclasses.replace(settings, custom_api_base_url="", custom_api_model="")
        with mock.patch.object(llm_module, "settings", replaced):
            result = asyncio.run(CustomApiProvider().generate("prompt", "fast"))
        self.assertEqual(result.provider, "fallback")


class TestFallbackQuestion(unittest.TestCase):
    def test_fill_blank_fallback_has_blank(self):
        payload = fallback_question("system_design", "fill_blank")
        self.assertIn("_____", payload["prompt"])


class TestDbMigration(unittest.TestCase):
    def test_old_interviews_table_gains_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "old.sqlite3"
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE interviews (id TEXT PRIMARY KEY, mode TEXT NOT NULL, topics_json TEXT NOT NULL,"
                " duration_minutes INTEGER NOT NULL, status TEXT NOT NULL, current_question_id TEXT,"
                " question_index INTEGER NOT NULL DEFAULT 0, started_at TEXT NOT NULL, finished_at TEXT)"
            )
            conn.execute(
                "INSERT INTO interviews VALUES ('keep-me', 'fast', '[]', 20, 'active', NULL, 0, '2026-01-01', NULL)"
            )
            conn.commit()
            conn.close()
            replaced = dataclasses.replace(settings, database_path=db_path)
            with mock.patch.object(db_module, "settings", replaced):
                db_module.init_db()
                db_module.init_db()
            conn = sqlite3.connect(db_path)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(interviews)").fetchall()}
            row = conn.execute("SELECT llm_provider, llm_model FROM interviews WHERE id = 'keep-me'").fetchone()
            conn.close()
        self.assertIn("llm_provider", columns)
        self.assertIn("llm_model", columns)
        self.assertEqual(row, (None, None))


class TestModelActivation(unittest.TestCase):
    def tearDown(self):
        clear_active_llama_model()

    def test_resolve_selectors(self):
        self.assertTrue(str(resolve_llama_model("fast")).endswith("LFM3-1.7B-Q4_K_M.gguf"))
        self.assertTrue(str(resolve_llama_model("lfm3-1.7b")).endswith("LFM3-1.7B-Q4_K_M.gguf"))
        self.assertTrue(str(resolve_llama_model("omni")).endswith("LFM3-Omni-2B-Q4_K_M.gguf"))
        self.assertEqual(resolve_llama_model("quality"), resolve_llama_model("lfm3-omni-2b"))

    def test_resolve_path_and_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "custom.gguf"
            model.write_bytes(b"fake")
            self.assertEqual(resolve_llama_model(str(model)), model)
        with self.assertRaises(ValueError):
            resolve_llama_model("nope.txt")
        with self.assertRaises(ValueError):
            resolve_llama_model("")

    def test_discover_starts_with_variants(self):
        models = discover_gguf_models()
        self.assertEqual([m["selector"] for m in models[:3]], ["fast", "quality", "audio"])
        for entry in models:
            self.assertIn("exists", entry)
            self.assertIn("size_bytes", entry)

    def test_activate_sets_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "custom.gguf"
            model.write_bytes(b"fake")
            ensure = mock.AsyncMock(return_value=True)
            with (
                mock.patch.object(llm_module, "ensure_llama_server", ensure),
                mock.patch.object(llm_module, "find_llama_server_bin", return_value="/fake/llama-server"),
                mock.patch.object(llm_module, "_health_ok", return_value=True),
                mock.patch.object(llm_module, "_probe_served_model", return_value=str(model)),
            ):
                result = asyncio.run(activate_llama_model(str(model)))
            self.assertEqual(result["model"], str(model))
            self.assertTrue(result["healthy"])
            # The override wins over the fast/quality mode mapping.
            self.assertEqual(model_for("lfm3-llamacpp", "quality"), str(model))
            clear_active_llama_model()
            self.assertTrue(model_for("lfm3-llamacpp", "quality").endswith("LFM3-Omni-2B-Q4_K_M.gguf"))

    def test_activate_missing_file_and_unhealthy(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.gguf"
            with self.assertRaises(ValueError):
                asyncio.run(activate_llama_model(str(missing)))
            model = Path(tmp) / "custom.gguf"
            model.write_bytes(b"fake")
            ensure = mock.AsyncMock(return_value=False)
            with (
                mock.patch.object(llm_module, "ensure_llama_server", ensure),
                mock.patch.object(llm_module, "find_llama_server_bin", return_value="/fake/llama-server"),
            ):
                with self.assertRaises(RuntimeError):
                    asyncio.run(activate_llama_model(str(model)))
            # Failed activation must not leave a stale override behind.
            self.assertTrue(model_for("lfm3-llamacpp", "fast").endswith("LFM3-1.7B-Q4_K_M.gguf"))


if __name__ == "__main__":
    unittest.main()
