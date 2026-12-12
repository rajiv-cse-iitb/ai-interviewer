from typing import Literal

from pydantic import BaseModel, Field

from .llm import resolve_provider


class InterviewCreate(BaseModel):
    mode: Literal["fast", "quality"] = "fast"
    topics: list[str] = Field(min_length=1)
    duration_minutes: int = Field(default=20, ge=5, le=120)
    llm_provider: str = Field(default_factory=lambda: resolve_provider(None))

    def resolved_llm_provider(self) -> str:
        return resolve_provider(self.llm_provider)


class AnswerRequest(BaseModel):
    text: str = ""
    selected_value: str | None = None
    code: str | None = None


class CodeRunRequest(BaseModel):
    code: str = ""


class ActivateModelRequest(BaseModel):
    # "fast" | "quality" | "omni" | "audio" | variant id | path to a .gguf file
    model: str = Field(min_length=1)
