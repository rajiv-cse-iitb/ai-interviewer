import asyncio
import hashlib
import json
import uuid
from typing import Any

from .config import settings
from .db import connect, now, row_json
from .llm import evaluate_answer, generate_question, model_for, resolve_provider
from .problem_bank import get_problem, problems_for_difficulty
from .runner import run_code

TOPICS = {"system_design": "System Design", "dsa": "DSA / Coding", "ml_depth": "ML Depth", "ml_breadth": "ML Breadth", "behavioral": "Behavioral Interview"}


def public_question(row: dict[str, Any]) -> dict[str, Any]:
    result = {"id": row["id"], "category": row["category"], "topic": row["topic"], "difficulty": row["difficulty"], "question_type": row["question_type"], "prompt": row["prompt"], "options": row.get("options", []), "hints": row.get("hints", [])}
    if row.get("question_type") == "coding":
        problem_payload = row.get("options") if isinstance(row.get("options"), dict) else {}
        result["problem"] = problem_payload
        result["options"] = []
        result["prompt"] = problem_payload.get("title", row["prompt"])
    return result


def _difficulty_label(difficulty: int) -> str:
    if difficulty >= 5:
        return "Hard"
    if difficulty >= 4:
        return "Medium"
    return "Easy"


def _create_coding_question(difficulty: int, seed: str) -> dict[str, Any]:
    label = _difficulty_label(difficulty)
    candidates = problems_for_difficulty(label) or problems_for_difficulty("Easy")
    if not candidates:
        raise ValueError("No coding problems are indexed for this difficulty")
    pick = int(hashlib.sha256(f"{seed}|coding|{difficulty}".encode()).hexdigest()[:8], 16) % len(candidates)
    problem = candidates[pick]
    slug = problem["slug"]
    question_id = hashlib.sha256(f"coding|{slug}".encode()).hexdigest()[:24]
    with connect() as conn:
        existing = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
        if existing:
            return row_json(existing)  # type: ignore[return-value]
        payload = {
            "problem_id": slug,
            "title": problem["title"],
            "difficulty_label": label,
            "tags": problem.get("tags", []),
            "description": problem["description"],
            "examples": problem.get("examples", []),
            "constraints": problem.get("constraints", []),
            "starter_code": problem["starter_code"],
            "func_name": problem["func_name"],
        }
        prompt = f"{problem['title']} ({label}). {problem['description']}"
        conn.execute(
            "INSERT OR IGNORE INTO questions (id, category, topic, difficulty, question_type, prompt, options_json, answer_json, rubric_json, hints_json, expected_concepts_json, provider, model, prompt_version, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                question_id,
                "dsa",
                "dsa",
                difficulty,
                "coding",
                prompt,
                json.dumps(payload),
                json.dumps(slug),
                json.dumps(problem["solution"].get("approach", [])),
                json.dumps(problem.get("hints", [])),
                json.dumps(problem.get("tags", [])),
                "problem-bank",
                slug,
                "coding-v1",
                now(),
            ),
        )
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
    return row_json(row)  # type: ignore[return-value]


async def create_question(topic: str, difficulty: int, mode: str, question_type: str, llm_provider: str | None = None, seed: str = "") -> dict[str, Any]:
    if question_type == "coding":
        return _create_coding_question(difficulty, seed or f"{topic}|{difficulty}")
    # Reuse the local question bank before asking the model to generate another item.
    with connect() as conn:
        existing = conn.execute("SELECT * FROM questions WHERE category = ? AND topic = ? AND difficulty = ? AND question_type = ? ORDER BY RANDOM() LIMIT 1", (topic, topic, difficulty, question_type)).fetchone()
    if existing:
        return row_json(existing)  # type: ignore[return-value]
    payload, generation = await generate_question(topic, difficulty, mode, question_type, llm_provider)
    prompt = payload.get("prompt", "")
    question_id = hashlib.sha256(f"{topic}|{difficulty}|{question_type}|{prompt}".encode()).hexdigest()[:24]
    with connect() as conn:
        conn.execute("""INSERT OR IGNORE INTO questions (id, category, topic, difficulty, question_type, prompt, options_json, answer_json, rubric_json, hints_json, expected_concepts_json, provider, model, prompt_version, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (question_id, topic, topic, difficulty, question_type, prompt, json.dumps(payload.get("options", [])), json.dumps(payload.get("answer", "")), json.dumps(payload.get("rubric", [])), json.dumps(payload.get("hints", [])), json.dumps(payload.get("expected_concepts", [])), generation.provider, generation.model, "mvp-v1", now()))
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
    return row_json(row)  # type: ignore[return-value]


async def create_interview(mode: str, topics: list[str], duration_minutes: int, llm_provider: str | None = None) -> dict[str, Any]:
    resolved_provider = resolve_provider(llm_provider)
    resolved_model = model_for(resolved_provider, mode)
    interview_id = str(uuid.uuid4())
    with connect() as conn:
        conn.execute("INSERT INTO interviews (id, mode, topics_json, duration_minutes, status, started_at, llm_provider, llm_model) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (interview_id, mode, json.dumps(topics), duration_minutes, "active", now(), resolved_provider, resolved_model))
    return await get_interview(interview_id)


async def next_question(interview_id: str) -> dict[str, Any]:
    interview = await get_interview(interview_id)
    if not interview or interview["status"] != "active":
        raise ValueError("Interview is not active")
    index = interview["question_index"]
    topic = interview["topics"][index % len(interview["topics"])]
    difficulty = min(5, 2 + index // 2)
    if topic == "dsa" and index % 3 == 2:
        question_type = "coding"
    elif index % 4 == 1:
        question_type = "mcq"
    elif index % 4 == 3:
        question_type = "fill_blank"
    else:
        question_type = "descriptive"
    question = await create_question(topic, difficulty, interview["mode"], question_type, interview.get("llm_provider"), seed=f"{interview_id}:{index}")
    with connect() as conn:
        conn.execute("UPDATE interviews SET current_question_id = ?, question_index = ? WHERE id = ?", (question["id"], index + 1, interview_id))
        conn.execute("INSERT INTO question_usages (id, interview_id, question_id, created_at) VALUES (?, ?, ?, ?)", (str(uuid.uuid4()), interview_id, question["id"], now()))
    return public_question(question)


async def get_interview(interview_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM interviews WHERE id = ?", (interview_id,)).fetchone()
        if not row:
            return None
        result = row_json(row)
        result["current_question"] = None
        if result["current_question_id"]:
            question = conn.execute("SELECT * FROM questions WHERE id = ?", (result["current_question_id"],)).fetchone()
            result["current_question"] = public_question(row_json(question)) if question else None
        result["answers"] = [row_json(answer) for answer in conn.execute("SELECT * FROM answers WHERE interview_id = ? ORDER BY created_at", (interview_id,)).fetchall()]
        return result


def _mcq_is_correct(question: dict[str, Any], submitted: str) -> bool:
    correct = str(question.get("answer", "")).strip()
    submitted = submitted.strip()
    if submitted.lower() == correct.lower():
        return True
    options = [str(option) for option in question.get("options", []) if str(option).strip()]
    if len(submitted) == 1 and submitted.upper() in "ABCD":
        index = ord(submitted.upper()) - ord("A")
        return index < len(options) and options[index].lower() == correct.lower()
    if submitted.isdigit():
        index = int(submitted)
        return 0 <= index < len(options) and options[index].lower() == correct.lower()
    return False


def _empty_review(score: int, summary: str, strengths: list[str], weaknesses: list[str], recommendation: str, feedback: str) -> dict[str, Any]:
    return {
        "score": score,
        "max_score": 5,
        "summary": summary,
        "feedback": feedback,
        "dimension_scores": {},
        "strengths": strengths,
        "weaknesses": weaknesses,
        "mistakes": weaknesses[:2],
        "improvement_plan": [recommendation],
        "model_answer_outline": [],
        "recommendation": recommendation,
    }


def evaluate(question: dict[str, Any], text: str, selected_value: str | None, skipped: bool, hints_used: int) -> dict[str, Any]:
    if skipped:
        return _empty_review(0, "Skipped", [], ["This topic needs another practice attempt."], "Review the topic and retry.", "This question was skipped, so there is no answer to review yet. Retry it after a short review of the topic.")
    answer = selected_value or text
    if question.get("question_type") == "mcq":
        score = 5 if _mcq_is_correct(question, answer) else 2
    elif question.get("question_type") == "fill_blank":
        correct = str(question.get("answer", "")).strip().lower()
        score = 5 if answer.strip().lower() == correct else 2
    else:
        score = 3 if len(answer.split()) >= 12 else 2
    score = max(1, score - hints_used)
    if score >= 4:
        feedback = "This answer covers the key point, so keep this structure. Next time, name one trade-off or example explicitly to make the reasoning easier to credit."
    else:
        feedback = "This answer is a start, but it is too thin to credit strongly. Expand it with a concrete example, the main trade-off, and step-by-step reasoning before the conclusion."
    return _empty_review(
        score,
        "Answer recorded for MVP evaluation.",
        ["Attempted the question"],
        [] if score >= 4 else ["Add more explanation, evidence, and trade-offs."],
        "Practice explaining the reasoning step by step.",
        feedback,
    )


def _grade_coding(question: dict[str, Any], code_text: str, hints_used: int) -> dict[str, Any]:
    payload = question.get("options") if isinstance(question.get("options"), dict) else {}
    problem = get_problem(payload.get("problem_id", "")) if payload else None
    if problem is None:
        return evaluate(question, code_text, None, False, hints_used)
    run = run_code(code_text, problem, include_hidden=True)
    total = run["total"] or 0
    passed = run["passed_count"]
    approach = [str(step) for step in problem["solution"].get("approach", [])]
    if run["compile_error"]:
        evaluation = _empty_review(
            0,
            "Code did not run.",
            [],
            [run["compile_error"]],
            "Fix the compile or runtime error first, then run the visible examples again.",
            f"Your code could not be graded because it stopped with an error: {run['compile_error']} Fix that error first, then run the examples before submitting again.",
        )
        evaluation["mistakes"] = [run["compile_error"]]
        evaluation["improvement_plan"] = ["Fix the error above and run the visible examples.", "Then follow the approach steps: " + " ".join(approach[:2])]
        evaluation["model_answer_outline"] = approach
        evaluation["dimension_scores"] = {"Problem Understanding": 1, "Algorithm Choice": 0, "Complexity Analysis": 0, "Correctness and Edge Cases": 0}
        return evaluation
    ratio_score = int(round(5 * passed / total)) if total else 0
    score = max(0, ratio_score - hints_used)
    mistakes: list[str] = []
    for row in run["results"]:
        if row.get("passed"):
            continue
        if row.get("error"):
            mistakes.append(f"Test {row['index'] + 1} raised an error: {row['error']}")
        elif row.get("visible"):
            mistakes.append(f"Input {row.get('args')}: expected {row.get('expected')}, got {row.get('got')}")
        else:
            mistakes.append(f"Hidden test {row['index'] + 1} failed.")
    if run["all_passed"]:
        feedback = f"Accepted. Your solution passed all {total} tests, including the hidden ones. Next, state its complexity out loud and re-solve it once from memory to make the pattern stick."
        strengths = ["All visible and hidden tests pass", f"Approach complexity: {problem['solution'].get('complexity', '')}"]
        weaknesses: list[str] = []
        plan = ["Re-solve this problem from memory without looking at your code.", "Explain the approach and complexity aloud in under two minutes."]
    else:
        feedback = f"Your solution passed {passed} of {total} tests. Look at the first failing input, trace your code on it by hand, and fix that case before changing the whole approach."
        strengths = ["Code runs and passes some tests"] if passed else []
        weaknesses = mistakes[:3] or ["Not all tests pass yet."]
        plan = approach[:3] + ["Trace the first failing input by hand, then patch that case."]
    evaluation = _empty_review(score, feedback[:80], strengths, weaknesses, plan[0] if plan else "Practice the approach steps.", feedback)
    evaluation["mistakes"] = mistakes[:4]
    evaluation["improvement_plan"] = plan[:5]
    evaluation["model_answer_outline"] = approach
    evaluation["dimension_scores"] = {
        "Problem Understanding": 5 if run["all_passed"] else (3 if passed else 1),
        "Algorithm Choice": ratio_score,
        "Complexity Analysis": ratio_score if run["all_passed"] else max(0, ratio_score - 1),
        "Correctness and Edge Cases": ratio_score,
    }
    return evaluation


async def save_answer(interview_id: str, text: str, selected_value: str | None, hints_used: int = 0, skipped: bool = False, code: str | None = None) -> dict[str, Any]:
    interview = await get_interview(interview_id)
    if not interview or not interview["current_question_id"]:
        raise ValueError("No current question")
    with connect() as conn:
        question = row_json(conn.execute("SELECT * FROM questions WHERE id = ?", (interview["current_question_id"],)).fetchone())
    evaluation = evaluate(question, text, selected_value, skipped, hints_used)
    answer_text = (selected_value or text or "").strip()
    stored_text = text
    if question.get("question_type") == "coding" and not skipped:
        code_text = code if code is not None else text
        stored_text = code_text
        evaluation = await asyncio.to_thread(_grade_coding, question, code_text or "", hints_used)
    elif settings.llm_evaluation_enabled and not skipped and question.get("question_type") not in {"mcq", "coding"} and answer_text:
        graded = await evaluate_answer(question, answer_text, interview["mode"], interview.get("llm_provider"), topic=question.get("topic") or question.get("category"))
        if graded is not None:
            graded["score"] = max(0, min(5, graded["score"] - hints_used))
            evaluation = graded
    with connect() as conn:
        conn.execute("INSERT INTO answers (id, interview_id, question_id, transcript, submitted_value, score, evaluation_json, hints_used, skipped, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (str(uuid.uuid4()), interview_id, question["id"], stored_text, selected_value, evaluation["score"], json.dumps(evaluation), hints_used, int(skipped), now()))
    return evaluation


async def finish_interview(interview_id: str) -> dict[str, Any]:
    with connect() as conn:
        conn.execute("UPDATE interviews SET status = 'completed', finished_at = ? WHERE id = ?", (now(), interview_id))
        answers = [row_json(row) for row in conn.execute("SELECT * FROM answers WHERE interview_id = ?", (interview_id,)).fetchall()]
        prompts = {}
        for answer in answers:
            row = conn.execute("SELECT prompt FROM questions WHERE id = ?", (answer["question_id"],)).fetchone()
            if row:
                prompts[answer["question_id"]] = row["prompt"]
    scores = [answer["score"] for answer in answers if answer["score"] is not None]
    weaknesses = [w for answer in answers for w in answer.get("evaluation", {}).get("weaknesses", [])]
    plan_items = [item for answer in answers for item in answer.get("evaluation", {}).get("improvement_plan", [])]
    dimension_totals: dict[str, list[int]] = {}
    for answer in answers:
        for name, value in (answer.get("evaluation", {}).get("dimension_scores") or {}).items():
            dimension_totals.setdefault(str(name), []).append(value)
    dimension_scores = {name: round(sum(values) / len(values), 2) for name, values in dimension_totals.items() if values}
    question_feedback = [
        {
            "question_id": answer["question_id"],
            "prompt": prompts.get(answer["question_id"], ""),
            "score": answer["score"],
            "feedback": answer.get("evaluation", {}).get("feedback", ""),
            "weaknesses": answer.get("evaluation", {}).get("weaknesses", []),
            "improvement_plan": answer.get("evaluation", {}).get("improvement_plan", []),
        }
        for answer in answers
    ]
    return {
        "interview_id": interview_id,
        "overall_score": round(sum(scores) / len(scores), 2) if scores else 0,
        "questions_answered": len(answers),
        "strengths": ["Completed a practice session."],
        "weaknesses": list(dict.fromkeys(weaknesses)) or ["Complete more questions to reveal targeted weaknesses."],
        "improvement_plan": list(dict.fromkeys(plan_items))[:8] or ["Practice explaining reasoning aloud.", "Use concrete examples and state trade-offs.", "Retry skipped questions after reviewing the topic."],
        "dimension_scores": dimension_scores,
        "question_feedback": question_feedback,
    }
