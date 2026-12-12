import asyncio
import os
import signal
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import ROOT, settings
from .db import connect, init_db
from .interview import TOPICS, create_interview, finish_interview, get_interview, next_question, save_answer
from .llm import (
    activate_llama_model,
    deactivate_llama_model,
    discover_gguf_models,
    llama_server_status,
    llm_catalog,
    model_for,
    resolve_provider,
    stop_managed_llama_server,
)
from .models import ActivateModelRequest, AnswerRequest, CodeRunRequest, InterviewCreate
from .problem_bank import DIFFICULTIES, PROBLEMS, get_problem, list_problems, public_problem, summary_problem
from .runner import run_code
from .skills import skill_catalog
from .speech import SPEECH_PROFILES, Transcription, get_speech_provider, speech_base_url


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    try:
        yield
    finally:
        stop_managed_llama_server()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
static_dir = ROOT / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def index():
    return FileResponse(static_dir / "index.html")


@app.get("/api/health")
async def health():
    default_provider = resolve_provider(None)
    return {
        "status": "ok",
        "storage": str(settings.database_path),
        "llm_provider": default_provider,
        "llm_models": {"fast": model_for(default_provider, "fast"), "quality": model_for(default_provider, "quality")},
        "speech_mode": "local-http" if speech_base_url() else "demo-fallback",
    }


@app.get("/api/models")
async def models():
    """Discoverable GGUF models plus live llama-server status."""
    return {"models": discover_gguf_models(), **llama_server_status()}


@app.post("/api/models/activate")
async def activate_model(payload: ActivateModelRequest):
    """Load the selected model into llama-server (managed by this app)."""
    try:
        return await activate_llama_model(payload.model)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/models/stop")
async def stop_model():
    """Clear the selected model and stop the app-managed llama-server."""
    return await deactivate_llama_model()


@app.post("/api/server/shutdown")
async def shutdown_server():
    """Stop the local development server from the frontend."""
    asyncio.get_running_loop().call_later(0.25, os.kill, os.getpid(), signal.SIGINT)
    return {"status": "shutting_down"}


@app.get("/api/config")
async def config():
    return {
        "topics": TOPICS,
        "profiles": SPEECH_PROFILES,
        "llm": llm_catalog(),
        "default_llm_provider": resolve_provider(None),
        "skills": skill_catalog(),
        "problem_bank": {
            "count": len(PROBLEMS),
            "by_difficulty": {level: sum(1 for p in PROBLEMS if p["difficulty"] == level) for level in DIFFICULTIES},
        },
    }


@app.get("/api/problems")
async def problems(difficulty: str = "", tag: str = "", q: str = ""):
    matched = list_problems(difficulty or None, tag or None, q or None)
    return {
        "problems": [summary_problem(problem) for problem in matched],
        "difficulties": list(DIFFICULTIES),
        "tags": sorted({tag_name for problem in PROBLEMS for tag_name in problem.get("tags", [])}),
        "count": len(matched),
        "total": len(PROBLEMS),
    }


@app.get("/api/problems/{problem_id}")
async def problem_detail(problem_id: str):
    problem = get_problem(problem_id)
    if not problem:
        raise HTTPException(404, "Problem not found")
    return public_problem(problem, include_solution=True)


@app.post("/api/problems/{problem_id}/run")
async def problem_run(problem_id: str, payload: CodeRunRequest):
    problem = get_problem(problem_id)
    if not problem:
        raise HTTPException(404, "Problem not found")
    return run_code(payload.code, problem, include_hidden=False)


@app.post("/api/problems/{problem_id}/submit")
async def problem_submit(problem_id: str, payload: CodeRunRequest):
    problem = get_problem(problem_id)
    if not problem:
        raise HTTPException(404, "Problem not found")
    return run_code(payload.code, problem, include_hidden=True)


@app.post("/api/interviews")
async def start_interview(payload: InterviewCreate):
    return await create_interview(payload.mode, payload.topics, payload.duration_minutes, payload.resolved_llm_provider())


@app.get("/api/interviews/{interview_id}")
async def interview(interview_id: str):
    result = await get_interview(interview_id)
    if not result:
        raise HTTPException(404, "Interview not found")
    return result


@app.post("/api/interviews/{interview_id}/next")
async def question(interview_id: str):
    try:
        return await next_question(interview_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/interviews/{interview_id}/answer")
async def answer(interview_id: str, payload: AnswerRequest):
    try:
        return await save_answer(interview_id, payload.text, payload.selected_value, code=payload.code)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/interviews/{interview_id}/audio")
async def audio_answer(interview_id: str, file: UploadFile = File(...)):
    interview_data = await get_interview(interview_id)
    if not interview_data:
        raise HTTPException(404, "Interview not found")
    content = await file.read()
    filename = f"{interview_id}-{uuid.uuid4().hex}.webm"
    (settings.media_dir / filename).write_bytes(content)
    warning = ""
    try:
        transcription = await get_speech_provider().transcribe(content, file.filename or "answer.webm", interview_data["mode"])
    except Exception as exc:
        warning = f"Speech gateway unavailable: {exc}"
        transcription = Transcription("Audio captured. Type your answer below to continue in demo mode.", "demo", "none")
    return {"transcript": transcription.text, "provider": transcription.provider, "model": transcription.model, "audio_path": f"media/{filename}", "warning": warning}


@app.post("/api/interviews/{interview_id}/hint")
async def hint(interview_id: str):
    current = await get_interview(interview_id)
    if not current or not current["current_question"]:
        raise HTTPException(400, "No current question")
    return {"hint": current["current_question"]["hints"][0] if current["current_question"]["hints"] else "Break the problem into smaller constraints."}


@app.post("/api/interviews/{interview_id}/skip")
async def skip(interview_id: str):
    try:
        evaluation = await save_answer(interview_id, "", None, skipped=True)
        return {"evaluation": evaluation, "next": await next_question(interview_id)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/interviews/{interview_id}/finish")
async def finish(interview_id: str):
    return await finish_interview(interview_id)


@app.post("/api/speech/synthesize")
async def synthesize(payload: dict):
    try:
        audio, content_type = await get_speech_provider().synthesize(payload.get("text", ""), payload.get("mode", "fast"))
    except Exception as exc:
        return JSONResponse({"available": False, "message": f"Speech gateway unavailable: {exc}"})
    if not audio:
        return JSONResponse({"available": False, "message": "Configure SPEECH_BASE_URL for local TTS."})
    filename = f"tts-{uuid.uuid4().hex}.wav"
    (settings.media_dir / filename).write_bytes(audio)
    return {"available": True, "url": f"/api/media/{filename}", "content_type": content_type}


@app.get("/api/media/{filename}")
async def media(filename: str):
    path = settings.media_dir / filename
    if not path.exists() or path.parent != settings.media_dir:
        raise HTTPException(404, "Media not found")
    return FileResponse(path)
