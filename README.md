# Local AI Interviewer

Local-first voice interview practice with LFM3 models as the LLM backend, plus an
optional custom API backend. It stores SQLite data and recordings in `data/`, has no
cloud-storage dependency, and runs immediately with deterministic demo fallbacks.

## Speech profiles → LFM3 models

| Profile | LLM model | Speech gateway models (if configured) |
|---|---|---|
| Fast | LFM3-1.7B (`LFM3-1.7B-Q4_K_M.gguf`) | Qwen3-ASR-0.6B + Kokoro-82M |
| Quality | LFM3-Omni-2B (`LFM3-Omni-2B-Q4_K_M.gguf`) | Qwen3-ASR-1.7B + Qwen3-TTS-0.6B |

LFM3-Audio-2B (`LFM3-Audio-2B-Q4_K_M.gguf`) is also registered and selectable by
pointing `LFM3_QUALITY_MODEL_PATH` / `QUALITY_LLM_MODEL` at it. All three GGUF files
share the same `lfm3` text architecture; the Omni and Audio files additionally carry
TTS (and for Audio, ASR) chat templates, but real speech in/out still goes through
the speech gateway below.

The GGUF files are not in this repo. Download the Q4_K_M builds from Hugging Face
(Liquid AI):

- Fast: [LFM3-1.7B-Q4_K_M.gguf](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf)
  from `LiquidAI/LFM3-1.7B-GGUF`
- Quality: [LFM3-Omni-2B-Q4_K_M.gguf](https://huggingface.co/LiquidAI/LFM3-Omni-2B-GGUF/resolve/main/LFM3-Omni-2B-Q4_K_M.gguf)
  from `LiquidAI/LFM3-Omni-2B-GGUF`
- Audio (optional): [LFM3-Audio-2B-Q4_K_M.gguf](https://huggingface.co/LiquidAI/LFM3-Audio-2B-GGUF/resolve/main/LFM3-Audio-2B-Q4_K_M.gguf)
  from `LiquidAI/LFM3-Audio-2B-GGUF`

For example: `curl -L -o LFM3-1.7B-Q4_K_M.gguf <linkabove>`.

The app looks for the files in `$HF_HUB_DIR`, else `$HF_HOME/hub`, else
`~/.cache/huggingface/hub`. Override any of them with `LFM3_FAST_MODEL_PATH`,
`LFM3_QUALITY_MODEL_PATH`, or `LFM3_AUDIO_MODEL_PATH`.

## LLM backends

Select the backend per interview on the setup screen, or set `LLM_PROVIDER`:

- **`lfm3-llamacpp`** (default) — a llama.cpp `llama-server` serving the LFM3 GGUFs
  through its OpenAI-compatible API. With `LFM3_MANAGE_SERVER=true` (default) the app
  starts the server itself (auto-detected binary, or set `LLAMA_SERVER_BIN`) and stops
  it on shutdown — nothing else to launch. A recent llama.cpp build is required; the
  Unsloth build at `~/.unsloth/llama.cpp` was verified.
  Build your own local copy (clones into `vendor/llama.cpp`, auto-detected first):
  `scripts/build_llama_cpp.sh`. Load/serve a model directly:
  `scripts/load_model.sh fast|quality|audio|path.gguf [--daemon|--stop|--status|--list]`
  (`scripts/run_llama_server.sh` remains as a foreground shortcut). On the setup
  screen, pick a model under **llama.cpp model** and press **Load selected model**
  (`POST /api/models/activate`; `GET /api/models` reports status) to activate it
  in the frontend — starting an interview activates the selection first.
- **`custom`** — any OpenAI-compatible chat API (`POST /v1/chat/completions`):
  another llama-server, Ollama's `/v1` endpoint, vLLM, LM Studio, or a hosted API.
  Configure `CUSTOM_API_BASE_URL`, `CUSTOM_API_MODEL` (or per-profile
  `CUSTOM_API_FAST_MODEL` / `CUSTOM_API_QUALITY_MODEL`), optional `CUSTOM_API_KEY`,
  and optional extra request fields via `CUSTOM_API_EXTRA_BODY`. A base URL with or
  without a trailing `/v1` works.
- **`ollama`** — Ollama's native chat API. Register the GGUFs first with
  `scripts/register_lfm3_ollama.sh`, then run `ollama serve`. Note: Ollama 0.35.0
  registers the files but fails to run them ("unknown model architecture: 'lfm3'"),
  because its bundled llama.cpp predates LFM3 support. Use a newer Ollama, or prefer
  the llama.cpp backend above.
- **`lfm3-direct`** — load the GGUF in-process with `llama-cpp-python`
  (`pip install -r requirements-lfm3.txt`). Optional; not needed for the default setup.
- **`fallback`** — deterministic demo questions and heuristic scoring. Always available.

Question generation uses the selected backend (with a JSON repair retry); descriptive
and fill-in answers are graded by the same backend when `LLM_EVALUATION=true`, with the
heuristic scorer as fallback. MCQ answers are always scored exactly.

## Interviewer and reviewer skills

Each topic is an interview round with its own skill in `app/skills.py`: a persona,
focus areas, question archetypes, probe questions, strong and weak answer signals,
and rubric dimensions. The skill for the question's topic is selected automatically
and shapes both the generated question and its rubric.

- **DSA / Coding Round** — constraints first, pattern and complexity reasoning, edge cases
- **System Design Round** — requirements and estimation, deep dive on one bottleneck, trade-offs
- **ML Depth Round** — formulation and leakage, validation, metrics, production readiness
- **ML Breadth Round** — fundamentals sweep with applied judgment and metric trade-offs
- **Behavioral Round** — STAR stories with personal ownership, impact, and reflection

The reviewer skill then grades each descriptive or fill-in reply against that round's
rubric dimensions and returns dimension scores, strengths, weaknesses, concrete
mistakes, an ordered improvement plan, a model answer outline, and a feedback
paragraph. MCQ answers are still scored exactly, and the heuristic scorer is the
fallback when no LLM backend is available. The finish report aggregates dimension
scores and per-question feedback.

The same playbooks are available to external agents as validated Muse skills in
`.agents/skills/interviewer-skill/SKILL.md` and `.agents/skills/reviewer-skill/SKILL.md`.
`GET /api/config` also returns the full skill catalog under `skills`.

## Coding practice and the DSA coding round

The DSA round includes tested coding questions, and the setup screen has a separate
**Coding practice** section structured like LeetCode:

- A searchable problem list with difficulty filters (Easy, Medium, Hard) and tags.
- A problem page with the description, worked examples, and constraints, plus a
  Solution tab with the approach, complexity, and reference code.
- A Python code editor with two modes: **Code editor + compiler** (Run checks the
  visible tests, Submit checks every test including hidden ones) and **Textpad** (a
  plain textpad for notes and pseudocode, with the compiler off).

Problems are indexed in `app/problem_bank.py` in LeetCode format: slug, title,
difficulty, tags, description, examples, constraints, starter code, hints, solution,
and test cases. The built-in bank holds 16 problems (6 Easy, 6 Medium, 4 Hard),
each with a reference solution that passes its own tests.

The full LeetCode catalogue — 2,913 free problems with statements, examples,
constraints, hints, starter code, and editorials — is indexed locally in
`data/leetcode.sqlite3` (full-text searchable). Rebuild it, and regenerate the
runnable export, with:

```bash
python3 scripts/build_leetcode_db.py --verify   # build catalogue + runnable set
python3 scripts/build_leetcode_db.py --search "sliding window two pointers"
```

LeetCode blocks automated catalogue requests, so the build reads a public JSON
snapshot (`data/source/merged_problems.json`, downloaded on first run from
`github.com/neenza/leetcode-problems`). The catalogue text is that snapshot's,
kept for local practice use.

Runnable problems are the subset that carries a verified reference solution
and tests in this app's `class Solution` format: the 16 built-ins plus 50 more
authored in `scripts/runnable_problems.py` (18 Easy, 27 Medium, 5 Hard),
exported to `data/problems.json` — 66 runnable problems in total. To add one,
append an entry there (slug, func_name, own-words statement, solution, tests),
then rebuild with `--verify`. You can also put any JSON list with the same
fields at `data/problems.json` (or set `PROBLEMS_JSON_PATH`) by hand; entries
are validated and override built-ins by slug.

In an interview, DSA questions cycle descriptive, MCQ, fill-in, and coding. Coding
questions come from the bank and grow harder as the session progresses: Easy first,
then Medium, then Hard. Submitted code is compiled and graded by its tests, and the
feedback names the failing inputs.

Code runs locally in a subprocess with a timeout. It is the candidate's own practice
code on their own machine, not a security sandbox for other people's code.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/check_lfm3.py   # shows found models, runtimes, and backend config
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Copy `.env.example` to `.env` to override models, the
llama-server location/port, the custom API, or the speech gateway.

## Speech gateway (optional)

Set `SPEECH_BASE_URL` (legacy), `CUSTOM_SPEECH_BASE_URL`, or
`CUSTOM_API_FOR_SPEECH=true` with `CUSTOM_API_BASE_URL` to point speech at an
OpenAI-compatible gateway (`/v1/audio/transcriptions` and `/v1/audio/speech`; see
`app/speech.py`). Without a gateway, recording falls back to "type your answer" demo
mode and spoken questions are silent. Gateway model names can be overridden with
`CUSTOM_STT_MODEL` / `CUSTOM_TTS_MODEL`.

## Included

- Backend (LFM3 / Ollama / custom API) and speech-profile selection per interview
- Browser audio recording and optional camera
- MCQ, descriptive, and fill-in-the-blank question rendering
- Hint, skip, answer, and finish actions
- Local SQLite question bank and interview history, with provider/model per question
- LFM3 GGUF loading through llama.cpp, with Ollama and in-process alternatives
- Custom OpenAI-compatible API support for both chat and speech
- Deterministic fallbacks at every layer, so the app always runs
- Final weakness and improvement report
