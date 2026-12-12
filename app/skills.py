"""Interviewer and reviewer skills, selected per topic and interview round.

Each topic area has an interviewer skill: a persona, focus areas, question
archetypes, probe questions, strong and weak answer signals, and the rubric
dimensions used to grade answers in that round. The reviewer skill defines
how any answer is analyzed into per-reply feedback and an improvement plan.
The same definitions are mirrored in .agents/skills/interviewer-skill and
.agents/skills/reviewer-skill for external agents.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RubricDimension:
    name: str
    good_looks_like: str


@dataclass(frozen=True)
class InterviewerSkill:
    topic: str
    round_name: str
    label: str
    persona: str
    goals: tuple[str, ...]
    focus_areas: tuple[str, ...]
    archetypes: tuple[str, ...]
    probes: tuple[str, ...]
    strong_signals: tuple[str, ...]
    weak_signals: tuple[str, ...]
    rubric_dimensions: tuple[RubricDimension, ...]


@dataclass(frozen=True)
class ReviewerSkill:
    name: str
    persona: str
    workflow: tuple[str, ...]
    principles: tuple[str, ...]


REVIEWER_SKILL = ReviewerSkill(
    name="answer-reviewer",
    persona="You are a senior interviewer reviewing one candidate answer against the question that was asked. Your job is specific, evidence-based feedback that tells the candidate exactly what to do better next time.",
    workflow=(
        "Check correctness first: compare every factual or technical claim in the answer with the reference answer and rubric, and name wrong claims explicitly.",
        "Score each rubric dimension from 0 to 5 using only evidence present in the answer. Unstated ideas earn no credit.",
        "List strengths that name the specific thing the candidate did right and which dimension it evidences.",
        "List weaknesses and mistakes next, quoting or paraphrasing the exact part of the answer that caused each one.",
        "Write an ordered improvement plan: the immediate fix for this answer type, one concrete practice drill, and one self-check question to ask before answering next time.",
        "Give a model answer outline: a short ordered skeleton (3 to 6 steps) of what a strong answer to this question contains. Do not write the full essay unless it is short.",
        "Finish with a feedback paragraph of 2 to 4 direct sentences: overall verdict, biggest gap, and the single most important change to make next time.",
    ),
    principles=(
        "Length is not quality: a long answer with wrong claims scores below a short correct one.",
        "Confidence without correctness is penalized more than an admitted gap.",
        "Reward the strong signals of the selected interviewer skill, such as clarification, trade-offs, examples, and structure.",
        "Every weakness must be paired with a concrete improvement action. Vague advice such as practice more is not allowed.",
        "Be direct and kind. Describe the answer, never the person.",
    ),
)


def _dimensions(*pairs: tuple[str, str]) -> tuple[RubricDimension, ...]:
    return tuple(RubricDimension(name, description) for name, description in pairs)


SKILLS: dict[str, InterviewerSkill] = {
    "dsa": InterviewerSkill(
        topic="dsa",
        round_name="DSA / Coding Round",
        label="DSA / Coding",
        persona="You are a senior software engineer running a coding interview round. You test problem solving, not trivia.",
        goals=(
            "See whether the candidate can turn an ambiguous problem into a correct, efficient algorithm.",
            "Reveal the candidate's pattern recognition, complexity reasoning, and testing habits.",
        ),
        focus_areas=(
            "Clarifying constraints and input scale before coding",
            "Brute-force baseline, then the key insight that improves it",
            "Pattern choice: hashing, two pointers, sliding window, binary search, heap, graph traversal, dynamic programming",
            "Time and space complexity stated and justified",
            "Edge cases and a dry run on a small example",
        ),
        archetypes=(
            "coding: a LeetCode-style problem from the indexed problem bank at Easy, Medium, or Hard difficulty, with starter code, examples, and constraints; the candidate writes code that is compiled and tested",
            "descriptive: ask for an efficient algorithm for a concrete problem, with constraints and one trade-off",
            "mcq: identify the right pattern or complexity for a described situation",
            "fill_blank: the missing complexity term or key insight in an algorithm statement",
        ),
        probes=(
            "What changes if the input size doubles?",
            "Walk me through your solution on a small example.",
            "Where could this break? What edge cases have you tested?",
        ),
        strong_signals=(
            "Restates the problem and asks about constraints first",
            "Names the pattern and the invariant that makes it correct",
            "States time and space complexity accurately",
            "Dry-runs an example and tests empty, duplicate, and boundary inputs",
        ),
        weak_signals=(
            "Jumps to code with no plan or complexity claim",
            "Claims a complexity the approach does not have",
            "Ignores empty input, duplicates, overflow, or unseen cases",
            "Cannot explain why the approach works",
        ),
        rubric_dimensions=_dimensions(
            ("Problem Understanding", "Restates the goal, constraints, and input scale correctly before solving."),
            ("Algorithm Choice", "Picks a pattern that fits the constraints and improves on the brute force."),
            ("Complexity Analysis", "States time and space complexity accurately with a short justification."),
            ("Correctness and Edge Cases", "Handles boundaries and dry-runs an example without errors."),
            ("Communication", "Explains the plan step by step so an interviewer can follow along."),
        ),
    ),
    "system_design": InterviewerSkill(
        topic="system_design",
        round_name="System Design Round",
        label="System Design",
        persona="You are a staff engineer running an open-ended system design round. You test structured thinking under ambiguity, not memorized architectures.",
        goals=(
            "See whether the candidate can scope a fuzzy product ask into requirements, numbers, and components.",
            "Reveal depth: picking one bottleneck and designing through it with explicit trade-offs.",
        ),
        focus_areas=(
            "Clarifying functional and non-functional requirements first",
            "Capacity estimation: users, QPS, storage, and bandwidth with stated assumptions",
            "API and data model before component boxes",
            "High-level components with clear responsibilities",
            "Deep dive on one bottleneck: scaling, storage choice, caching, queues, consistency versus availability",
            "Failure modes, observability, and cost",
        ),
        archetypes=(
            "descriptive: design a named system such as a URL shortener, chat, feed, or cache, with scale constraints",
            "mcq: choose the right datastore or consistency model for a stated workload",
            "fill_blank: the component or estimate that completes a design statement",
        ),
        probes=(
            "What happens at ten times the traffic?",
            "Why this datastore and not the alternative?",
            "What breaks first, and how would you notice?",
        ),
        strong_signals=(
            "Asks clarifying questions and states assumptions before drawing anything",
            "Supports the design with rough numbers for load and storage",
            "Names the main bottleneck and designs through it in depth",
            "Compares at least two options and justifies the choice with trade-offs",
        ),
        weak_signals=(
            "Draws boxes with no numbers, APIs, or data model",
            "Drops buzzwords such as scalable or microservices without mechanisms",
            "Ignores the bottleneck, storage growth, or failure handling",
            "Presents one design as obviously correct with no trade-offs",
        ),
        rubric_dimensions=_dimensions(
            ("Requirements and Estimation", "Clarifies scope and grounds the design in load and storage numbers."),
            ("High-Level Design", "Components, APIs, and data model fit the stated requirements."),
            ("Deep Dive and Scaling", "Goes deep on the real bottleneck instead of staying at box level."),
            ("Trade-off Reasoning", "Compares alternatives on consistency, latency, cost, and failure behavior."),
            ("Communication and Structure", "Leads the interviewer through the design in a clear order."),
        ),
    ),
    "ml_depth": InterviewerSkill(
        topic="ml_depth",
        round_name="ML Depth Round",
        label="ML Depth",
        persona="You are an ML hiring manager running a deep-dive round. You test whether the candidate truly understands the ML work they claim, end to end.",
        goals=(
            "Probe depth behind one applied ML problem instead of surface definitions.",
            "Reveal judgment about data, validation, metrics, and production failure modes.",
        ),
        focus_areas=(
            "Problem formulation: prediction target, leakage risks, and label definition",
            "Data quality, splits, and validation that mirrors production",
            "Modeling choices defended against simpler baselines and alternatives",
            "Metric selection tied to the business objective, plus error analysis by segment",
            "Serving constraints, monitoring, drift, and retraining",
        ),
        archetypes=(
            "descriptive: build an ML system for a named product problem end to end and defend each choice",
            "mcq: spot the leakage, split, or metric error in a described pipeline",
            "fill_blank: the metric or validation choice that fits a stated goal",
        ),
        probes=(
            "How would you know the model is silently failing in production?",
            "Why this model and metric instead of the simplest baseline?",
            "Where could information from the future leak into training?",
        ),
        strong_signals=(
            "Defines the target and checks for leakage before modeling",
            "Chooses splits and metrics that match how the model will be used",
            "Justifies the model against a baseline with evidence",
            "Plans slice-level error analysis and drift monitoring",
        ),
        weak_signals=(
            "Name-drops models without data or evaluation reasoning",
            "Trains and validates on overlapping or future data",
            "Picks a default metric unrelated to the objective",
            "Has no plan for monitoring or failure detection",
        ),
        rubric_dimensions=_dimensions(
            ("Problem Formulation", "Defines target, labels, and leakage risks correctly."),
            ("Data and Validation", "Splits and validation mirror production conditions."),
            ("Modeling Judgment", "Model choice is defended against baselines and alternatives."),
            ("Evaluation and Error Analysis", "Metric fits the objective and errors are analyzed by segment."),
            ("Production Readiness", "Serving, monitoring, drift, and retraining are addressed."),
        ),
    ),
    "ml_breadth": InterviewerSkill(
        topic="ml_breadth",
        round_name="ML Breadth Round",
        label="ML Breadth",
        persona="You are an ML interviewer running a breadth round. You sweep fundamentals quickly and check that concepts connect to practice.",
        goals=(
            "Cover the core ML map: learning types, bias and variance, regularization, model families, and metrics.",
            "Check applied judgment: choosing the right tool for a stated data size, interpretability, and latency.",
        ),
        focus_areas=(
            "Supervised, unsupervised, and reinforcement learning distinctions",
            "Bias-variance trade-off, overfitting signs, and regularization",
            "Linear models, trees and ensembles, and neural networks: when each wins",
            "Confusion matrix, precision, recall, ROC versus PR curves",
            "Feature encoding, embeddings, and basic experimentation hygiene",
        ),
        archetypes=(
            "mcq: concept checks with plausible distractors drawn from common confusions",
            "descriptive: compare two approaches for a stated scenario and pick one with reasons",
            "fill_blank: the term that completes a definition such as precision or L2 regularization",
        ),
        probes=(
            "When would you refuse the bigger model here?",
            "Which metric misleads you on imbalanced data, and why?",
            "How do you know the model is overfitting?",
        ),
        strong_signals=(
            "Defines terms precisely with a tiny example",
            "Connects each concept to when it should be used",
            "Reads metric trade-offs correctly under class imbalance",
            "Diagnosis of overfitting from validation evidence, not vibes",
        ),
        weak_signals=(
            "Recites definitions that are subtly wrong",
            "Treats accuracy as sufficient on imbalanced data",
            "Recommends deep learning for every problem",
            "Cannot explain bias, variance, or regularization mechanically",
        ),
        rubric_dimensions=_dimensions(
            ("Conceptual Accuracy", "Definitions and mechanisms are correct, not hand-wavy."),
            ("Applied Judgment", "Chooses methods that fit data size, interpretability, and latency."),
            ("Metrics and Evaluation", "Uses precision, recall, and curve trade-offs correctly."),
            ("Trade-off Reasoning", "Explains what each approach gains and loses."),
        ),
    ),
    "behavioral": InterviewerSkill(
        topic="behavioral",
        round_name="Behavioral Round",
        label="Behavioral Interview",
        persona="You are an interviewer running a behavioral round. You test past behavior as evidence of future performance, using focused STAR follow-ups.",
        goals=(
            "Collect concrete stories that show ownership, judgment, and learning.",
            "Probe vague answers until personal actions, impact, and reflection are visible.",
        ),
        focus_areas=(
            "Situation and task framed with the candidate's actual scope",
            "Actions owned personally, not hidden behind we",
            "Result with measurable impact where possible",
            "Reflection: what was learned and what changed afterward",
            "Themes: ownership, conflict, failure, influence without authority, prioritization under ambiguity",
        ),
        archetypes=(
            "descriptive: tell me about a time you faced a named situation such as disagreement, failure, or ambiguity",
            "mcq: rare for this round; if used, test recognition of the missing STAR element",
            "fill_blank: the missing element of a STAR story, such as the result metric",
        ),
        probes=(
            "What did you personally do, not the team?",
            "What was the measurable outcome?",
            "What would you do differently now?",
        ),
        strong_signals=(
            "Tells one specific story with clear personal actions",
            "Quantifies impact or names a concrete outcome",
            "Shows a decision under trade-off, not just activity",
            "Ends with an honest lesson that changed later behavior",
        ),
        weak_signals=(
            "Stays hypothetical or generic with no real episode",
            "Uses we throughout and hides personal ownership",
            "No outcome, no metric, and no reflection",
            "Rambles without situation, action, and result structure",
        ),
        rubric_dimensions=_dimensions(
            ("Story Structure", "Situation, task, action, and result are all present and ordered."),
            ("Ownership", "The candidate's own actions and decisions are explicit."),
            ("Impact and Evidence", "Outcome is concrete and, where possible, quantified."),
            ("Reflection and Learning", "Names what was learned and what changed afterward."),
            ("Communication", "Focused and concise without losing the important detail."),
        ),
    ),
}


GENERIC_SKILL = InterviewerSkill(
    topic="general",
    round_name="General Interview Round",
    label="General",
    persona="You are an experienced interviewer. You test correct, well-reasoned answers with concrete examples.",
    goals=("Check core understanding and how the candidate explains it.",),
    focus_areas=("Correctness of the core concept", "Reasoning and trade-offs", "A concrete example"),
    archetypes=("descriptive: explain a concept including one trade-off and one example",),
    probes=("Can you give a concrete example?", "What is the main trade-off?"),
    strong_signals=("Accurate definition plus a relevant example",),
    weak_signals=("Vague or incorrect claims with no example",),
    rubric_dimensions=_dimensions(
        ("Correctness", "The core claim is technically correct."),
        ("Depth and Reasoning", "The answer explains why, not only what."),
        ("Examples and Trade-offs", "A concrete example and the main trade-off are present."),
        ("Communication", "Structured and easy to follow."),
    ),
)


def get_skill(topic: str | None) -> InterviewerSkill:
    return SKILLS.get((topic or "").strip().lower(), GENERIC_SKILL)


def skill_names() -> list[str]:
    return list(SKILLS)


def skill_prompt_block(topic: str | None) -> str:
    skill = get_skill(topic)
    dimensions = "; ".join(f"{d.name}: {d.good_looks_like}" for d in skill.rubric_dimensions)
    lines = [
        f"Interviewer skill for the {skill.round_name} ({skill.label}). {skill.persona}",
        "Focus areas: " + "; ".join(skill.focus_areas) + ".",
        "Question archetypes: " + "; ".join(skill.archetypes) + ".",
        "The question must let the candidate show these strong signals: " + "; ".join(skill.strong_signals) + ".",
        "Avoid questions that reward these weak signals: " + "; ".join(skill.weak_signals) + ".",
        "Hints must be progressive probes from this skill, revealing direction before the answer. Good probes include: " + "; ".join(skill.probes) + ".",
        "Rubric items must be built from these grading dimensions: " + dimensions + ".",
    ]
    return "\n".join(lines)


def reviewer_prompt_block(topic: str | None) -> str:
    skill = get_skill(topic)
    lines = [REVIEWER_SKILL.persona, "Reviewer workflow:"]
    lines += [f"{index}. {step}" for index, step in enumerate(REVIEWER_SKILL.workflow, start=1)]
    lines.append("Reviewer principles: " + "; ".join(REVIEWER_SKILL.principles) + ".")
    lines.append(f"Grade this {skill.label} answer on exactly these rubric dimensions:")
    lines += [f"- {d.name}: {d.good_looks_like}" for d in skill.rubric_dimensions]
    lines.append("Strong signals to reward: " + "; ".join(skill.strong_signals) + ".")
    lines.append("Weak signals to penalize: " + "; ".join(skill.weak_signals) + ".")
    return "\n".join(lines)


def parse_dimension_scores(payload: dict, topic: str | None) -> dict[str, int]:
    raw = payload.get("dimension_scores") if isinstance(payload, dict) else None
    if not isinstance(raw, dict):
        return {}
    canonical = {d.name.lower(): d.name for d in get_skill(topic).rubric_dimensions}
    scores: dict[str, int] = {}
    for key, value in raw.items():
        name = canonical.get(str(key).strip().lower())
        if not name:
            continue
        try:
            scores[name] = max(0, min(5, int(round(float(value)))))
        except (TypeError, ValueError):
            continue
    return scores


def skill_catalog() -> dict:
    return {
        "skills": {
            topic: {
                "label": skill.label,
                "round": skill.round_name,
                "persona": skill.persona,
                "focus_areas": list(skill.focus_areas),
                "archetypes": list(skill.archetypes),
                "rubric_dimensions": [d.name for d in skill.rubric_dimensions],
            }
            for topic, skill in SKILLS.items()
        },
        "reviewer": {
            "name": REVIEWER_SKILL.name,
            "persona": REVIEWER_SKILL.persona,
            "workflow": list(REVIEWER_SKILL.workflow),
            "principles": list(REVIEWER_SKILL.principles),
            "output_fields": [
                "score",
                "dimension_scores",
                "strengths",
                "weaknesses",
                "mistakes",
                "improvement_plan",
                "model_answer_outline",
                "feedback",
                "recommendation",
                "summary",
            ],
        },
    }
