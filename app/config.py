import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

try:
    from dotenv import load_dotenv
except ImportError:  # Allows the module to be inspected before dependencies are installed.
    def load_dotenv() -> None:
        return None

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def _hub_dir() -> Path:
    override = os.getenv("HF_HUB_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    hf_home = os.getenv("HF_HOME", "").strip() or str(Path.home() / ".cache" / "huggingface")
    return Path(hf_home).expanduser() / "hub"


def is_loopback_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1", "0.0.0.0"} or host.endswith(".local")


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Local AI Interviewer")
    database_path: Path = ROOT / os.getenv("DATABASE_PATH", "data/interviewer.sqlite3")
    media_dir: Path = ROOT / os.getenv("MEDIA_DIR", "data/media")
    problems_json_path: Path = ROOT / os.getenv("PROBLEMS_JSON_PATH", "data/problems.json")

    # LLM backend selection: lfm3-llamacpp | lfm3-direct | ollama | custom | fallback
    llm_provider: str = os.getenv("LLM_PROVIDER", "lfm3-llamacpp").strip().lower()
    llm_timeout_seconds: float = _env_float("LLM_TIMEOUT_SECONDS", 180.0)
    llm_temperature: float = _env_float("LLM_TEMPERATURE", 0.3)
    llm_max_tokens: int = _env_int("LLM_MAX_TOKENS", 1024)
    llm_evaluation_enabled: bool = _env_bool("LLM_EVALUATION", True)

    # LFM3 GGUF files in the Hugging Face hub cache.
    hf_hub_dir: Path = _hub_dir()
    lfm3_fast_path: Path = Path(os.getenv("LFM3_FAST_MODEL_PATH", "")).expanduser() if os.getenv("LFM3_FAST_MODEL_PATH") else _hub_dir() / "LFM3-1.7B-Q4_K_M.gguf"
    lfm3_quality_path: Path = Path(os.getenv("LFM3_QUALITY_MODEL_PATH", "")).expanduser() if os.getenv("LFM3_QUALITY_MODEL_PATH") else _hub_dir() / "LFM3-Omni-2B-Q4_K_M.gguf"
    lfm3_audio_path: Path = Path(os.getenv("LFM3_AUDIO_MODEL_PATH", "")).expanduser() if os.getenv("LFM3_AUDIO_MODEL_PATH") else _hub_dir() / "LFM3-Audio-2B-Q4_K_M.gguf?download=true"

    # llama.cpp server (primary verified runtime for the LFM3 GGUF files).
    llama_server_base_url: str = os.getenv("LLAMA_SERVER_BASE_URL", "http://127.0.0.1:18080/v1").strip().rstrip("/")
    llama_server_bin: str = os.getenv("LLAMA_SERVER_BIN", "").strip()
    llama_port: int = _env_int("LLAMA_PORT", 18080)
    llama_ctx_size: int = _env_int("LLAMA_CTX_SIZE", 8192)
    llama_threads: int = _env_int("LLAMA_THREADS", 0)
    lfm3_manage_server: bool = _env_bool("LFM3_MANAGE_SERVER", True)
    # Local llama.cpp clone built by scripts/build_llama_cpp.sh; its
    # build/bin/llama-server is auto-detected before PATH/unsloth builds.
    llama_cpp_dir: Path = ROOT / os.getenv("LLAMA_CPP_DIR", "vendor/llama.cpp")

    # Ollama (native API). Model names must be registered with scripts/register_lfm3_ollama.sh.
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/")
    fast_llm_model: str = os.getenv("FAST_LLM_MODEL", "lfm3-1.7b").strip()
    quality_llm_model: str = os.getenv("QUALITY_LLM_MODEL", "lfm3-omni-2b").strip()
    audio_llm_model: str = os.getenv("AUDIO_LLM_MODEL", "lfm3-audio-2b").strip()

    # Custom OpenAI-compatible API (llama.cpp server, Ollama /v1, vLLM, LM Studio, hosted APIs).
    custom_api_base_url: str = os.getenv("CUSTOM_API_BASE_URL", "").strip().rstrip("/")
    custom_api_key: str = os.getenv("CUSTOM_API_KEY", "").strip()
    custom_api_model: str = os.getenv("CUSTOM_API_MODEL", "").strip()
    custom_api_fast_model: str = os.getenv("CUSTOM_API_FAST_MODEL", "").strip()
    custom_api_quality_model: str = os.getenv("CUSTOM_API_QUALITY_MODEL", "").strip()
    custom_api_extra_body: dict = field(default_factory=lambda: _json_object(os.getenv("CUSTOM_API_EXTRA_BODY", "")))

    # Legacy speech gateway settings plus custom-API-for-speech settings.
    speech_base_url: str = os.getenv("SPEECH_BASE_URL", "").strip().rstrip("/")
    speech_timeout_seconds: float = _env_float("SPEECH_TIMEOUT_SECONDS", 30.0)
    speech_api_key: str = os.getenv("SPEECH_API_KEY", "").strip()
    custom_speech_base_url: str = os.getenv("CUSTOM_SPEECH_BASE_URL", "").strip().rstrip("/")
    custom_api_for_speech: bool = _env_bool("CUSTOM_API_FOR_SPEECH", False)
    custom_stt_model: str = os.getenv("CUSTOM_STT_MODEL", "").strip()
    custom_tts_model: str = os.getenv("CUSTOM_TTS_MODEL", "").strip()
    custom_tts_voice: str = os.getenv("CUSTOM_TTS_VOICE", "interviewer").strip() or "interviewer"


def _json_object(raw: str) -> dict:
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


settings = Settings()
settings.database_path.parent.mkdir(parents=True, exist_ok=True)
settings.media_dir.mkdir(parents=True, exist_ok=True)
