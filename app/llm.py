import asyncio
import importlib.util
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .config import ROOT, is_loopback_url, settings
from .skills import parse_dimension_scores, reviewer_prompt_block, skill_prompt_block

PROVIDER_LABELS = {
    "lfm3-llamacpp": "LFM3 local (llama.cpp)",
    "lfm3-direct": "LFM3 in-process (llama-cpp-python)",
    "ollama": "Ollama",
    "custom": "Custom API",
    "fallback": "Demo fallback",
}

_PROVIDER_ALIASES = {
    "lfm3": "lfm3-llamacpp",
    "llamacpp": "lfm3-llamacpp",
    "llama.cpp": "lfm3-llamacpp",
    "llama-server": "lfm3-llamacpp",
    "direct": "lfm3-direct",
    "openai": "custom",
    "custom-api": "custom",
    "custom_api": "custom",
}


def resolve_provider(name: str | None = None) -> str:
    raw = (name if name is not None else settings.llm_provider or "").strip().lower()
    canonical = _PROVIDER_ALIASES.get(raw, raw)
    return canonical if canonical in PROVIDER_LABELS else "fallback"


def _resolve_audio_path() -> Path:
    path = settings.lfm3_audio_path
    if path.exists():
        return path
    matches = sorted(settings.hf_hub_dir.glob("LFM3-Audio-2B*.gguf")) if settings.hf_hub_dir.exists() else []
    return matches[0] if matches else path


def lfm3_variant_paths() -> list[dict]:
    variants = [
        ("lfm3-1.7b", "LFM3-1.7B", settings.lfm3_fast_path, settings.fast_llm_model, ["text", "chat"]),
        ("lfm3-omni-2b", "LFM3-Omni-2B", settings.lfm3_quality_path, settings.quality_llm_model, ["text", "chat", "tts chat template in GGUF"]),
        ("lfm3-audio-2b", "LFM3-Audio-2B", _resolve_audio_path(), settings.audio_llm_model, ["text", "chat", "ASR and TTS chat templates in GGUF"]),
    ]
    result = []
    for variant_id, label, path, ollama_model, capabilities in variants:
        result.append({
            "id": variant_id,
            "label": label,
            "path": str(path),
            "exists": path.exists(),
            "size_bytes": path.stat().st_size if path.exists() else 0,
            "ollama_model": ollama_model,
            "capabilities": capabilities,
        })
    return result


def model_for(provider_name: str, mode: str) -> str:
    provider = resolve_provider(provider_name)
    if provider == "lfm3-llamacpp" and _active_llama_model:
        return _active_llama_model
    if provider in {"lfm3-llamacpp", "lfm3-direct"}:
        return str(settings.lfm3_fast_path if mode == "fast" else settings.lfm3_quality_path)
    if provider == "ollama":
        return settings.fast_llm_model if mode == "fast" else settings.quality_llm_model
    if provider == "custom":
        if mode == "fast":
            return settings.custom_api_fast_model or settings.custom_api_model
        return settings.custom_api_quality_model or settings.custom_api_model
    return "deterministic-local"


def find_llama_server_bin() -> str:
    if settings.llama_server_bin:
        return settings.llama_server_bin
    vendor_dir = settings.llama_cpp_dir
    candidates = [
        vendor_dir / "build" / "bin" / "llama-server",
        vendor_dir / "llama-server",
    ]
    for candidate in candidates:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    found = shutil.which("llama-server")
    if found:
        return found
    candidates = [
        Path.home() / ".unsloth" / "llama.cpp" / "llama-server",
        Path.home() / ".unsloth" / "llama.cpp" / "build" / "bin" / "llama-server",
        Path.home() / "Downloads" / "llama.cpp" / "build" / "bin" / "llama-server",
        Path.home() / "Documents" / "llama.cpp" / "build" / "bin" / "llama-server",
    ]
    for candidate in candidates:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return ""


def _origin(base_url: str) -> str:
    parsed = urlparse(base_url)
    return f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else base_url.rstrip("/")


def openai_chat_url(base_url: str) -> str:
    base = base_url.strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


def _http_client(base_url: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(settings.llm_timeout_seconds, connect=3.0),
        trust_env=not is_loopback_url(base_url),
    )


def _no_proxy_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _health_ok(base_url: str, timeout: float = 2.0) -> bool:
    try:
        request = urllib.request.Request(f"{_origin(base_url)}/health", method="GET")
        with _no_proxy_opener().open(request, timeout=timeout) as response:
            return 200 <= response.status < 300
    except Exception:
        return False


_managed_proc: subprocess.Popen | None = None
_managed_model: str = ""
_active_llama_model: str = ""
_server_lock = threading.Lock()


def _ensure_llama_server_sync(model_path: str) -> bool:
    global _managed_proc, _managed_model
    base_url = settings.llama_server_base_url
    with _server_lock:
        if _managed_proc is not None and _managed_proc.poll() is None and _managed_model == model_path:
            return True
        if _managed_proc is not None and _managed_proc.poll() is None:
            _managed_proc.terminate()
            try:
                _managed_proc.wait(timeout=10)
            except Exception:
                _managed_proc.kill()
            _managed_proc, _managed_model = None, ""
        if _health_ok(base_url):
            return True
        if not settings.lfm3_manage_server:
            return False
        binary = find_llama_server_bin()
        if not binary or not Path(model_path).exists():
            return False
        parsed = urlparse(base_url)
        port = str(parsed.port or settings.llama_port)
        host = parsed.hostname or "127.0.0.1"
        command = [binary, "-m", model_path, "--host", host, "--port", port, "-c", str(settings.llama_ctx_size), "--jinja"]
        if settings.llama_threads > 0:
            command += ["-t", str(settings.llama_threads)]
        log_path = settings.media_dir.parent / "llama-server.log"
        env = dict(os.environ, NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        try:
            with open(log_path, "ab") as log_file:
                _managed_proc = subprocess.Popen(command, stdout=log_file, stderr=subprocess.STDOUT, env=env, cwd=str(ROOT))
            _managed_model = model_path
        except Exception:
            _managed_proc, _managed_model = None, ""
            return False
        deadline = time.time() + 90
        while time.time() < deadline:
            if _managed_proc.poll() is not None:
                _managed_proc, _managed_model = None, ""
                return False
            if _health_ok(base_url):
                return True
            time.sleep(0.5)
        return False


async def ensure_llama_server(model_path: str) -> bool:
    if not settings.lfm3_manage_server and not find_llama_server_bin():
        return _health_ok(settings.llama_server_base_url)
    return await asyncio.to_thread(_ensure_llama_server_sync, model_path)


def stop_managed_llama_server() -> None:
    global _managed_proc, _managed_model
    with _server_lock:
        if _managed_proc is not None and _managed_proc.poll() is None:
            _managed_proc.terminate()
            try:
                _managed_proc.wait(timeout=10)
            except Exception:
                _managed_proc.kill()
        _managed_proc, _managed_model = None, ""


# ---------------------------------------------------------------------------
# Explicit model activation (frontend model picker -> llama-server).
# A selector is "fast" | "quality" | "omni" | "audio" | a variant id such as
# "lfm3-omni-2b" | a path to a .gguf file (absolute, or relative to the repo
# root / hub dir). Activating sets an override used by model_for() for the
# lfm3-llamacpp provider and ensures llama-server is serving that file;
# switching models restarts the managed server, reusing the existing
# _ensure_llama_server_sync machinery.
_MODEL_SELECTOR_ALIASES = {
    "fast": "fast",
    "lfm3-1.7b": "fast",
    "quality": "quality",
    "omni": "quality",
    "lfm3-omni-2b": "quality",
    "audio": "audio",
    "lfm3-audio-2b": "audio",
}


def resolve_llama_model(selector: str) -> Path:
    raw = (selector or "").strip()
    if not raw:
        raise ValueError("No model selected. Choose a model such as 'fast', 'quality', or a .gguf path.")
    lowered = raw.lower()
    if lowered in _MODEL_SELECTOR_ALIASES:
        variant = _MODEL_SELECTOR_ALIASES[lowered]
        if variant == "fast":
            return settings.lfm3_fast_path
        if variant == "quality":
            return settings.lfm3_quality_path
        return _resolve_audio_path()
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        rooted = ROOT / candidate
        candidate = rooted if rooted.exists() or candidate.suffix == ".gguf" else candidate
    if candidate.suffix.lower() != ".gguf":
        raise ValueError(f"Unknown model '{selector}'. Use fast, quality, audio, or a path to a .gguf file.")
    if not candidate.is_absolute():
        in_hub = settings.hf_hub_dir / candidate.name
        candidate = in_hub if in_hub.exists() else ROOT / candidate
    return candidate


def discover_gguf_models() -> list[dict]:
    """All loadable models for the picker: the three LFM3 variants first
    (selector = variant name), then any other .gguf files in the hub dir
    (selector = absolute path)."""
    seen: set[str] = set()
    models: list[dict] = []
    for selector, variant in (("fast", "lfm3-1.7b"), ("quality", "lfm3-omni-2b"), ("audio", "lfm3-audio-2b")):
        path = resolve_llama_model(selector)
        seen.add(str(path.resolve()) if path.exists() else str(path))
        models.append({
            "selector": selector,
            "id": variant,
            "label": path.name,
            "path": str(path),
            "exists": path.exists(),
            "size_bytes": path.stat().st_size if path.exists() else 0,
        })
    if settings.hf_hub_dir.exists():
        for path in sorted(settings.hf_hub_dir.glob("*.gguf")):
            key = str(path.resolve())
            if key in seen:
                continue
            seen.add(key)
            models.append({
                "selector": str(path),
                "id": path.stem,
                "label": path.name,
                "path": str(path),
                "exists": True,
                "size_bytes": path.stat().st_size,
            })
    return models


def _probe_served_model(base_url: str, timeout: float = 2.0) -> str:
    try:
        request = urllib.request.Request(f"{_origin(base_url)}/v1/models", method="GET")
        with _no_proxy_opener().open(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
        data = payload.get("data") or []
        return str(data[0].get("id", "")) if data else ""
    except Exception:
        return ""


def llama_server_status() -> dict:
    binary = find_llama_server_bin()
    healthy = _health_ok(settings.llama_server_base_url)
    # active_model reports what the server on the port actually serves
    # (probed from /v1/models), which can differ from selected_model when
    # an externally started server already holds the port.
    served = _probe_served_model(settings.llama_server_base_url) if healthy else ""
    active = served or _managed_model or _active_llama_model
    return {
        "binary": binary,
        "binary_found": bool(binary),
        "base_url": settings.llama_server_base_url,
        "healthy": healthy,
        "managed": _managed_proc is not None and _managed_proc.poll() is None,
        "managed_model": _managed_model,
        "served_model": served,
        "active_model": active,
        "selected_model": _active_llama_model,
    }


def clear_active_llama_model() -> None:
    global _active_llama_model
    with _server_lock:
        _active_llama_model = ""


async def activate_llama_model(selector: str) -> dict:
    """Load the selected GGUF into llama-server and mark it active.

    Raises ValueError for an unknown selector or missing model file, and
    RuntimeError when no usable llama-server binary exists or the server
    does not become healthy. When an externally started server (for
    example via scripts/load_model.sh --daemon) already holds the port,
    it is reused as-is; the returned status reports what it actually
    serves so the frontend can show a mismatch.
    """
    global _active_llama_model
    path = resolve_llama_model(selector)
    if not path.exists():
        raise ValueError(f"Model file not found: {path}. Set HF_HOME/HF_HUB_DIR or the LFM3_*_MODEL_PATH variables.")
    if not settings.lfm3_manage_server and not find_llama_server_bin() and not _health_ok(settings.llama_server_base_url):
        raise RuntimeError("llama-server binary not found and LFM3_MANAGE_SERVER=false. Run scripts/build_llama_cpp.sh, or start the model with scripts/load_model.sh.")
    with _server_lock:
        _active_llama_model = str(path)
    if not await ensure_llama_server(str(path)):
        with _server_lock:
            _active_llama_model = ""
        binary = find_llama_server_bin()
        hint = f"llama-server binary: {binary}. " if binary else "No llama-server binary found; run scripts/build_llama_cpp.sh. "
        raise RuntimeError(f"llama-server did not become healthy at {settings.llama_server_base_url}. {hint}See data/llama-server.log.")
    status = llama_server_status()
    return {"model": str(path), "selector": selector.strip(), **status}


async def deactivate_llama_model() -> dict:
    """Clear the frontend selection and stop the app-managed server."""
    clear_active_llama_model()
    stop_managed_llama_server()
    return llama_server_status()


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str


class LLMProvider:
    name: str = "fallback"

    async def generate(self, prompt: str, mode: str) -> LLMResult:
        raise NotImplementedError


def _fallback_result() -> LLMResult:
    return LLMResult("", "fallback", "deterministic-local")


def _content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                parts.append(str(part.get("text", "")))
        return "".join(parts)
    return str(content or "")


class OllamaProvider(LLMProvider):
    name = "ollama"

    async def generate(self, prompt: str, mode: str) -> LLMResult:
        model = model_for(self.name, mode)
        try:
            async with _http_client(settings.ollama_base_url) as client:
                response = await client.post(
                    f"{settings.ollama_base_url}/api/chat",
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": "Reply with only valid JSON. Do not add markdown fences or commentary."},
                            {"role": "user", "content": prompt},
                        ],
                        "stream": False,
                        "format": "json",
                        "options": {"temperature": settings.llm_temperature, "num_predict": settings.llm_max_tokens},
                    },
                )
                response.raise_for_status()
                payload = response.json()
                text = _content_to_text((payload.get("message") or {}).get("content", "")) or str(payload.get("response", ""))
                return LLMResult(text, self.name, model) if text else _fallback_result()
        except Exception:
            return _fallback_result()


class LlamaCppProvider(LLMProvider):
    name = "lfm3-llamacpp"

    async def generate(self, prompt: str, mode: str) -> LLMResult:
        model = model_for(self.name, mode)
        if not await ensure_llama_server(model):
            return _fallback_result()
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Reply with only valid JSON. Do not add markdown fences or commentary."},
                {"role": "user", "content": prompt},
            ],
            "temperature": settings.llm_temperature,
            "max_tokens": settings.llm_max_tokens,
            "chat_template_kwargs": {"enable_thinking": False, "preserve_thinking": False},
        }
        try:
            async with _http_client(settings.llama_server_base_url) as client:
                response = await client.post(openai_chat_url(settings.llama_server_base_url), json=payload)
                response.raise_for_status()
                choices = response.json().get("choices") or []
                text = _content_to_text(((choices[0].get("message") or {}).get("content", "") if choices else ""))
                return LLMResult(text, self.name, model) if text else _fallback_result()
        except Exception:
            return _fallback_result()


class CustomApiProvider(LLMProvider):
    name = "custom"

    async def generate(self, prompt: str, mode: str) -> LLMResult:
        model = model_for(self.name, mode)
        if not settings.custom_api_base_url or not model:
            return _fallback_result()
        headers = {"Content-Type": "application/json"}
        if settings.custom_api_key:
            headers["Authorization"] = f"Bearer {settings.custom_api_key}"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Reply with only valid JSON. Do not add markdown fences or commentary."},
                {"role": "user", "content": prompt},
            ],
            "temperature": settings.llm_temperature,
            "max_tokens": settings.llm_max_tokens,
            "response_format": {"type": "json_object"},
        }
        payload.update(settings.custom_api_extra_body)
        url = openai_chat_url(settings.custom_api_base_url)
        try:
            async with _http_client(settings.custom_api_base_url) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 400:
                    payload.pop("response_format", None)
                    response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                choices = response.json().get("choices") or []
                text = _content_to_text(((choices[0].get("message") or {}).get("content", "") if choices else ""))
                return LLMResult(text, self.name, model) if text else _fallback_result()
        except Exception:
            return _fallback_result()


_direct_models: dict[str, object] = {}
_direct_lock = threading.Lock()


class DirectGgufProvider(LLMProvider):
    name = "lfm3-direct"

    def _load(self, model_path: str):
        with _direct_lock:
            if model_path not in _direct_models:
                from llama_cpp import Llama

                kwargs = {"model_path": model_path, "n_ctx": settings.llama_ctx_size, "verbose": False}
                if settings.llama_threads > 0:
                    kwargs["n_threads"] = settings.llama_threads
                _direct_models[model_path] = Llama(**kwargs)
            return _direct_models[model_path]

    def _generate_sync(self, prompt: str, model_path: str) -> str:
        model = self._load(model_path)
        messages = [
            {"role": "system", "content": "Reply with only valid JSON. Do not add markdown fences or commentary."},
            {"role": "user", "content": prompt},
        ]
        common = {"messages": messages, "temperature": settings.llm_temperature, "max_tokens": settings.llm_max_tokens}
        try:
            result = model.create_chat_completion(response_format={"type": "json_object"}, **common)
        except TypeError:
            result = model.create_chat_completion(**common)
        choices = result.get("choices") or []
        return _content_to_text(((choices[0].get("message") or {}).get("content", "") if choices else ""))

    async def generate(self, prompt: str, mode: str) -> LLMResult:
        model = model_for(self.name, mode)
        if importlib.util.find_spec("llama_cpp") is None or not Path(model).exists():
            return _fallback_result()
        try:
            text = await asyncio.to_thread(self._generate_sync, prompt, model)
            return LLMResult(text, self.name, model) if text else _fallback_result()
        except Exception:
            return _fallback_result()


class LocalFallbackProvider(LLMProvider):
    name = "fallback"

    async def generate(self, prompt: str, mode: str) -> LLMResult:
        return _fallback_result()


def get_llm_provider(name: str | None = None) -> LLMProvider:
    provider = resolve_provider(name)
    if provider == "ollama":
        return OllamaProvider()
    if provider == "lfm3-llamacpp":
        return LlamaCppProvider()
    if provider == "lfm3-direct":
        return DirectGgufProvider()
    if provider == "custom":
        return CustomApiProvider()
    return LocalFallbackProvider()


def llm_catalog() -> dict:
    binary = find_llama_server_bin()
    fast_exists = settings.lfm3_fast_path.exists()
    quality_exists = settings.lfm3_quality_path.exists()
    providers = [
        {
            "id": "lfm3-llamacpp",
            "label": PROVIDER_LABELS["lfm3-llamacpp"],
            "description": "Local LFM3 GGUF files served by llama-server. The app can start the server for you.",
            "available": bool(binary and fast_exists and quality_exists),
            "detail": (f"llama-server: {binary}" if binary else "llama-server binary not found. Run scripts/build_llama_cpp.sh or set LLAMA_SERVER_BIN.")
            + ("" if fast_exists and quality_exists else " LFM3 model file missing in the hub dir."),
            "models": {"fast": model_for("lfm3-llamacpp", "fast"), "quality": model_for("lfm3-llamacpp", "quality")},
        },
        {
            "id": "lfm3-direct",
            "label": PROVIDER_LABELS["lfm3-direct"],
            "description": "Load the LFM3 GGUF inside this process with llama-cpp-python (see requirements-lfm3.txt).",
            "available": importlib.util.find_spec("llama_cpp") is not None and fast_exists,
            "detail": "Installed via requirements-lfm3.txt." if importlib.util.find_spec("llama_cpp") is not None else "llama-cpp-python is not installed in this environment.",
            "models": {"fast": model_for("lfm3-direct", "fast"), "quality": model_for("lfm3-direct", "quality")},
        },
        {
            "id": "ollama",
            "label": PROVIDER_LABELS["ollama"],
            "description": "Ollama native chat API. Register models with scripts/register_lfm3_ollama.sh. Needs an Ollama build with LFM3 support.",
            "available": shutil.which("ollama") is not None,
            "detail": f"Ollama at {settings.ollama_base_url}. Start it with: ollama serve",
            "models": {"fast": model_for("ollama", "fast"), "quality": model_for("ollama", "quality")},
        },
        {
            "id": "custom",
            "label": PROVIDER_LABELS["custom"],
            "description": "Any OpenAI-compatible chat API: llama.cpp server, Ollama /v1, vLLM, LM Studio, or a hosted API.",
            "available": bool(settings.custom_api_base_url and model_for("custom", "fast")),
            "detail": (f"Custom API at {settings.custom_api_base_url}." if settings.custom_api_base_url else "Set CUSTOM_API_BASE_URL and CUSTOM_API_MODEL (or CUSTOM_API_FAST_MODEL) in .env."),
            "models": {"fast": model_for("custom", "fast"), "quality": model_for("custom", "quality")},
        },
        {
            "id": "fallback",
            "label": PROVIDER_LABELS["fallback"],
            "description": "Deterministic demo questions and heuristic scoring. Always available.",
            "available": True,
            "detail": "No model required.",
            "models": {"fast": "deterministic-local", "quality": "deterministic-local"},
        },
    ]
    return {
        "default_provider": resolve_provider(None),
        "providers": providers,
        "lfm3_variants": lfm3_variant_paths(),
        "llama_models": discover_gguf_models(),
        "llama_status": llama_server_status(),
    }


def extract_json(text: str) -> dict | None:
    if not text or not str(text).strip():
        return None
    cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", str(text).strip())
    candidates = [cleaned]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if 0 <= start < end:
        candidates.append(cleaned[start:end + 1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            return parsed if isinstance(parsed, dict) else None
        except (json.JSONDecodeError, ValueError):
            continue
    if 0 <= start:
        try:
            parsed, _index = json.JSONDecoder().raw_decode(cleaned[start:])
            return parsed if isinstance(parsed, dict) else None
        except (json.JSONDecodeError, ValueError):
            return None
    return None


def _string_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _map_mcq_answer(answer: str, options: list[str]) -> str | None:
    if answer in options:
        return answer
    lowered = {option.lower(): option for option in options}
    if answer.lower() in lowered:
        return lowered[answer.lower()]
    if len(answer) == 1 and answer.upper() in "ABCD":
        index = ord(answer.upper()) - ord("A")
        return options[index] if index < len(options) else None
    if answer.isdigit():
        index = int(answer)
        return options[index] if 0 <= index < len(options) else None
    matches = [option for option in options if answer.lower() and (option.lower().startswith(answer.lower()) or answer.lower().startswith(option.lower()))]
    return matches[0] if len(matches) == 1 else None


def normalize_question(payload: dict, topic: str, question_type: str) -> dict | None:
    if not isinstance(payload, dict):
        return None
    prompt = str(payload.get("prompt") or "").strip()
    if not prompt:
        return None
    options = _string_list(payload.get("options", []))
    answer = str(payload.get("answer", "") or "").strip()
    rubric = _string_list(payload.get("rubric", []))
    hints = _string_list(payload.get("hints", []))
    concepts = _string_list(payload.get("expected_concepts", []))
    if question_type == "mcq":
        options = options[:4]
        if len(options) < 2:
            return None
        mapped = _map_mcq_answer(answer, options)
        if mapped is None:
            return None
        answer = mapped
    else:
        options = []
        if question_type == "fill_blank" and "_____" not in prompt:
            prompt = f"{prompt} Fill in the blank: _____"
    return {"prompt": prompt, "options": options, "answer": answer, "rubric": rubric, "hints": hints, "expected_concepts": concepts}


def _question_prompt(topic: str, difficulty: int, question_type: str) -> str:
    type_rules = {
        "mcq": "options must contain exactly 4 distinct strings and answer must be exactly one of those option strings.",
        "fill_blank": "options must be an empty array. The prompt must contain _____ and answer must be the missing word or short phrase.",
        "descriptive": "options must be an empty array. Ask for an explanation with a trade-off and a practical example.",
    }.get(question_type, "options must be an empty array.")
    return (
        "Create one technically correct interview question as strict JSON.\n"
        f"Topic: {topic}\nDifficulty: {difficulty}/5\nType: {question_type}\n"
        f"{skill_prompt_block(topic)}\n"
        f"Rules: {type_rules}\n"
        "Return only one JSON object with keys: prompt, options, answer, rubric, hints, expected_concepts.\n"
        "rubric, hints and expected_concepts must be arrays of short strings. Keep the whole object concise."
    )


async def generate_question(topic: str, difficulty: int, mode: str, question_type: str, provider_name: str | None = None) -> tuple[dict, LLMResult]:
    provider = get_llm_provider(provider_name)
    prompt = _question_prompt(topic, difficulty, question_type)
    result = await provider.generate(prompt, mode)
    normalized = normalize_question(extract_json(result.text) or {}, topic, question_type) if result.text else None
    if normalized:
        return normalized, result
    if result.text:
        repair = prompt + "\nYour previous output was not valid usable JSON. Return only one valid JSON object now, with no markdown fences and no commentary."
        retry = await provider.generate(repair, mode)
        normalized = normalize_question(extract_json(retry.text) or {}, topic, question_type) if retry.text else None
        if normalized:
            return normalized, retry
        if retry.provider != "fallback":
            result = retry
    return fallback_question(topic, question_type), result


async def evaluate_answer(question: dict, answer_text: str, mode: str, provider_name: str | None = None, topic: str | None = None) -> dict | None:
    provider = get_llm_provider(provider_name)
    if provider.name == "fallback":
        return None
    resolved_topic = topic or question.get("topic") or question.get("category")
    prompt = (
        f"{reviewer_prompt_block(resolved_topic)}\n"
        "Review one interview answer as strict JSON.\n"
        f"Question: {question.get('prompt', '')}\n"
        f"Reference answer: {question.get('answer', '')}\n"
        f"Rubric: {json.dumps(question.get('rubric', []))}\n"
        f"Expected concepts: {json.dumps(question.get('expected_concepts', []))}\n"
        f"Candidate answer: {answer_text}\n"
        "Return only one JSON object with keys: score, dimension_scores, strengths, weaknesses, mistakes, improvement_plan, model_answer_outline, feedback, recommendation, summary.\n"
        "score must be an integer from 0 to 5. dimension_scores must be an object mapping each rubric dimension name above to an integer from 0 to 5. "
        "strengths, weaknesses, mistakes, improvement_plan and model_answer_outline must be arrays of short strings. improvement_plan must be ordered drills, most important first. "
        "feedback must be 2 to 4 sentences. recommendation must be a short string naming the single most important next drill."
    )
    result = await provider.generate(prompt, mode)
    payload = extract_json(result.text) if result.text else None
    if not payload:
        return None
    try:
        score = int(round(float(payload.get("score", 0))))
    except (TypeError, ValueError):
        return None
    strengths = _string_list(payload.get("strengths", []))
    weaknesses = _string_list(payload.get("weaknesses", []))
    mistakes = _string_list(payload.get("mistakes", []))
    improvement_plan = _string_list(payload.get("improvement_plan", []))
    outline = _string_list(payload.get("model_answer_outline", []))
    dimension_scores = parse_dimension_scores(payload, resolved_topic)
    recommendation_value = payload.get("recommendation", "")
    recommendation = recommendation_value.strip() if isinstance(recommendation_value, str) and recommendation_value.strip() else "; ".join(_string_list(recommendation_value))
    if not recommendation and improvement_plan:
        recommendation = improvement_plan[0]
    summary = str(payload.get("summary", "") or "").strip() or "Graded by the selected LLM backend."
    feedback = str(payload.get("feedback", "") or "").strip() or summary
    return {
        "score": max(0, min(5, score)),
        "max_score": 5,
        "summary": summary,
        "feedback": feedback,
        "dimension_scores": dimension_scores,
        "strengths": strengths[:4],
        "weaknesses": weaknesses[:4],
        "mistakes": mistakes[:4],
        "improvement_plan": improvement_plan[:5],
        "model_answer_outline": outline[:6],
        "recommendation": recommendation or "Practice explaining the reasoning step by step.",
    }


def fallback_question(topic: str, question_type: str) -> dict:
    if question_type == "mcq":
        return {"prompt": f"Which statement best describes a key idea in {topic}?", "options": ["It removes all trade-offs", "It is chosen based on constraints and expected behavior", "It always has constant time complexity", "It never needs testing"], "answer": "It is chosen based on constraints and expected behavior", "rubric": ["Recognizes constraints and trade-offs"], "hints": ["Think about how engineering choices depend on requirements."], "expected_concepts": [topic, "trade-offs"]}
    if question_type == "fill_blank":
        return {"prompt": f"Fill in the blank: In {topic}, a good design is chosen based on _____ and expected behavior.", "options": [], "answer": "constraints", "rubric": ["Recognizes constraints and trade-offs"], "hints": ["Think about requirements and expected behavior."], "expected_concepts": [topic, "trade-offs"]}
    return {"prompt": f"Explain an important concept in {topic}, including one trade-off and one practical example.", "options": [], "answer": f"A correct answer defines {topic}, discusses a trade-off, and gives an example.", "rubric": ["Defines the concept", "Explains a trade-off", "Provides an example"], "hints": [f"Start with a simple definition of {topic}.", "Then explain when it is useful and what it costs."], "expected_concepts": [topic, "trade-offs", "example"]}
