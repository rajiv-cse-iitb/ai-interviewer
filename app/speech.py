import io
from dataclasses import dataclass

import httpx

from .config import is_loopback_url, settings

SPEECH_PROFILES = {
    "fast": {"name": "Fast", "stt_model": "Qwen/Qwen3-ASR-0.6B", "tts_model": "hexgrad/Kokoro-82M", "llm_model": "LFM3-1.7B", "description": "Lower latency and lighter local hardware requirements."},
    "quality": {"name": "Quality", "stt_model": "Qwen/Qwen3-ASR-1.7B", "tts_model": "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice", "llm_model": "LFM3-Omni-2B", "description": "Better recognition and more expressive speech."},
}


def speech_base_url() -> str:
    if settings.speech_base_url:
        return settings.speech_base_url
    if settings.custom_speech_base_url:
        return settings.custom_speech_base_url
    if settings.custom_api_for_speech:
        return settings.custom_api_base_url
    return ""


def _speech_client(base_url: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=settings.speech_timeout_seconds, trust_env=not is_loopback_url(base_url))


def _headers() -> dict:
    headers = {}
    key = settings.speech_api_key or settings.custom_api_key
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


@dataclass
class Transcription:
    text: str
    provider: str
    model: str


class SpeechProvider:
    async def transcribe(self, content: bytes, filename: str, mode: str) -> Transcription:
        raise NotImplementedError

    async def synthesize(self, text: str, mode: str) -> tuple[bytes, str]:
        raise NotImplementedError


class LocalSpeechHTTPProvider(SpeechProvider):
    """Adapter for a local or custom speech gateway.

    POST /v1/audio/transcriptions with multipart file + model and return {text}.
    POST /v1/audio/speech with JSON input/model/voice/response_format and return WAV bytes.
    Set SPEECH_BASE_URL, CUSTOM_SPEECH_BASE_URL, or CUSTOM_API_FOR_SPEECH=true with
    CUSTOM_API_BASE_URL to choose the gateway.
    """

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    async def transcribe(self, content: bytes, filename: str, mode: str) -> Transcription:
        model = settings.custom_stt_model or SPEECH_PROFILES[mode]["stt_model"]
        async with _speech_client(self.base_url) as client:
            response = await client.post(
                f"{self.base_url}/v1/audio/transcriptions",
                files={"file": (filename, io.BytesIO(content), "audio/webm")},
                data={"model": model},
                headers=_headers(),
            )
            response.raise_for_status()
            return Transcription(response.json().get("text", ""), "local-http", model)

    async def synthesize(self, text: str, mode: str) -> tuple[bytes, str]:
        model = settings.custom_tts_model or SPEECH_PROFILES[mode]["tts_model"]
        async with _speech_client(self.base_url) as client:
            response = await client.post(
                f"{self.base_url}/v1/audio/speech",
                json={"model": model, "input": text, "voice": settings.custom_tts_voice, "response_format": "wav"},
                headers=_headers(),
            )
            response.raise_for_status()
            return response.content, "audio/wav"


class DemoSpeechProvider(SpeechProvider):
    async def transcribe(self, content: bytes, filename: str, mode: str) -> Transcription:
        return Transcription("Audio captured. Type your answer below to continue in demo mode.", "demo", "none")

    async def synthesize(self, text: str, mode: str) -> tuple[bytes, str]:
        return b"", "audio/wav"


def get_speech_provider() -> SpeechProvider:
    base_url = speech_base_url()
    return LocalSpeechHTTPProvider(base_url) if base_url else DemoSpeechProvider()
