import json
import logging
import re
from typing import Any

from db import connection, latest_session, progress_for
from llm import llm_client

logger = logging.getLogger("skillmentor.tools")


def _tool(name: str) -> None:
    logger.info("TOOL  %s", name)


def _days(goal: str) -> int | None:
    match = re.search(r"\b(\d+)\s*(?:day|days)\b", goal, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _subject(goal: str) -> str:
    lower = goal.lower()
    for subject in ("kubernetes", "docker", "python", "fastapi", "sql", "git"):
        if subject in lower:
            return subject.title()
    match = re.search(r"learn\s+(.+?)(?:\s+in\s+\d+\s+days?|[.!?]|$)", goal, re.IGNORECASE)
    return (match.group(1).strip().title() if match else "the requested skill")


def evaluate_goal_feasibility(goal: str, skill_level: str) -> dict[str, Any]:
    _tool("evaluate_goal_feasibility")
    days, lower, subject = _days(goal), goal.lower(), _subject(goal)
    mastery = any(word in lower for word in ("master", "expert", "advanced"))
    if days and days <= 1 and mastery:
        status = "unrealistic"
        adjusted = f"Learn {subject} fundamentals in {days} day"
        reason = "Mastery requires sustained practice; the short timeline can support fundamentals only."
    elif days and days <= 2:
        status = "aggressive"
        adjusted = f"Learn practical {subject} fundamentals in {days} days"
        reason = "The timeline is tight, so the plan prioritizes essential concepts and one practical exercise."
    else:
        status = "realistic"
        adjusted = goal.strip()
        reason = "The requested scope and timeline are suitable for a focused introductory plan."
    fallback = {
        "feasibility_status": status,
        "adjusted_goal": adjusted,
        "feasibility_reason": reason,
    }
    return llm_client.json_response(
        task="Evaluate goal feasibility and narrow the goal when required.",
        context={"goal": goal, "skill_level": skill_level, "timeline_days": days},
        fallback=fallback,
    )


def check_prerequisites(goal: str, skill_level: str) -> dict[str, Any]:
    _tool("check_prerequisites")
    lower = goal.lower()
    if "kubernetes" in lower:
        prerequisites = ["Container fundamentals", "Docker basics", "Command-line basics"]
    elif "docker" in lower:
        prerequisites = ["Command-line basics", "Basic application concepts"]
    elif "fastapi" in lower:
        prerequisites = ["Python basics", "HTTP and JSON basics"]
    elif "python" in lower:
        prerequisites = ["Basic computer and file-system usage"]
    else:
        prerequisites = ["Basic terminology for the subject"]
    missing = prerequisites if skill_level == "beginner" else prerequisites[:1] if skill_level == "intermediate" else []
    action = (
        f"Insert {', '.join(missing)} before the core topics."
        if missing
        else "No prerequisite insertion is needed."
    )
    fallback = {"prerequisites": prerequisites, "missing_prerequisites": missing, "prerequisite_action": action}
    return llm_client.json_response(
        task="Identify prerequisites and which ones the learner is likely missing.",
        context={"goal": goal, "skill_level": skill_level},
        fallback=fallback,
    )


def select_learning_strategy(
    goal: str, skill_level: str, feasibility_status: str, missing_prerequisites: list[str]
) -> dict[str, Any]:
    _tool("select_learning_strategy")
    days = _days(goal)
    if feasibility_status in {"aggressive", "unrealistic"} and days and days <= 2:
        strategy, reason = "crash_course", "The timeline is short, so only high-value fundamentals and practice are included."
    elif skill_level == "beginner" or missing_prerequisites:
        strategy, reason = "concept_first", "The learner needs a clear mental model before practical tasks."
    elif skill_level == "advanced":
        strategy, reason = "project_first", "An advanced learner benefits most from learning through a realistic build."
    else:
        strategy, reason = "hands_on_practice", "The learner has enough foundation to learn through guided exercises."
    fallback = {"selected_strategy": strategy, "strategy_reason": reason}
    return llm_client.json_response(
        task="Select exactly one learning strategy.",
        context={
            "goal": goal,
            "skill_level": skill_level,
            "feasibility_status": feasibility_status,
            "missing_prerequisites": missing_prerequisites,
            "allowed": ["concept_first", "example_first", "project_first", "revision_first", "hands_on_practice", "crash_course"],
        },
        fallback=fallback,
    )


def generate_learning_plan(goal: str, strategy: str, missing_prerequisites: list[str]) -> list[str]:
    _tool("generate_learning_plan")
    lower = goal.lower()
    if "docker" in lower:
        plan = ["Containers vs VMs", "Images and containers", "Dockerfile basics", "Docker Compose basics", "Mini project"]
    elif "kubernetes" in lower:
        plan = ["Container and Docker refresher", "Kubernetes architecture", "Pods and deployments", "Services", "Mini deployment exercise"]
    elif "python" in lower:
        plan = ["Values and variables", "Control flow", "Functions", "Collections", "Mini project"]
    else:
        subject = _subject(goal)
        plan = [f"{subject} foundations", "Core concepts", "Guided example", "Hands-on practice", "Mini project"]
    if missing_prerequisites and not any("refresher" in item.lower() for item in plan):
        prerequisite_topic = f"Prerequisite: {missing_prerequisites[0]}"
        if "docker" not in lower:  # Preserve the requested Docker demo's exact five-topic plan.
            plan = [prerequisite_topic, *plan[:4]]
    fallback = {"learning_plan": plan[:5]}
    result = llm_client.json_response(
        task="Create a practical ordered learning plan of 3 to 5 short topic names.",
        context={"goal": goal, "strategy": strategy, "missing_prerequisites": missing_prerequisites},
        fallback=fallback,
    )
    value = result.get("learning_plan", plan)
    return value[:5] if isinstance(value, list) and len(value) >= 3 else plan[:5]


def generate_lesson(topic: str, skill_level: str) -> str:
    _tool("generate_lesson")
    if topic == "Containers vs VMs":
        lesson = (
            "### Containers vs VMs\n\n"
            "A virtual machine packages an entire guest operating system. A container shares the host OS kernel and "
            "packages only the application and its dependencies, so it usually starts faster and uses fewer resources.\n\n"
            "**Example:** If a web app needs Python 3.12, a container image can bundle the app and Python runtime. "
            "The same image then runs consistently on a laptop or server with Docker."
        )
    else:
        lesson = (
            f"### {topic}\n\n{topic} is the first building block for this goal. Start by learning what it does, "
            "when to use it, and one limitation.\n\n"
            f"**Example:** Explain {topic} in your own words, then identify it in a small real-world scenario."
        )
    fallback = {"current_lesson": lesson}
    result = llm_client.json_response(
        task="Teach the topic simply in under 180 words with one concrete example.",
        context={"topic": topic, "skill_level": skill_level},
        fallback=fallback,
    )
    return str(result.get("current_lesson", lesson))


def generate_quiz(topic: str) -> list[dict[str, Any]]:
    _tool("generate_quiz")
    if topic == "Containers vs VMs":
        quiz = [
            {"type": "concept", "question": "What is one key difference between a container and a virtual machine?", "expected_answer": "A container shares the host OS kernel, while a VM includes a guest operating system.", "keywords": ["kernel", "guest", "operating system", "lighter"]},
            {"type": "concept", "question": "Why do containers usually start faster than virtual machines?", "expected_answer": "They do not need to boot a complete guest operating system.", "keywords": ["boot", "guest", "operating system", "share"]},
            {"type": "scenario", "question": "You need the same Python app environment on a laptop and server. What would you package, and why?", "expected_answer": "Package the app and dependencies in a container image for a consistent environment.", "keywords": ["image", "dependencies", "consistent", "container"]},
        ]
    else:
        quiz = [
            {"type": "concept", "question": f"Define {topic} in your own words.", "expected_answer": f"A clear definition of {topic}.", "keywords": topic.lower().split()},
            {"type": "concept", "question": f"When would you use {topic}?", "expected_answer": "A valid use case and reason.", "keywords": ["use", "because", "when"]},
            {"type": "scenario", "question": f"Give one practical example involving {topic}.", "expected_answer": "A concrete, relevant example.", "keywords": ["example", "application", "project"]},
        ]
    fallback = {"quiz": quiz}
    result = llm_client.json_response(
        task="Create exactly three quiz items: two concept questions and one scenario question. Include expected_answer and keywords.",
        context={"topic": topic},
        fallback=fallback,
    )
    value = result.get("quiz", quiz)
    return value if isinstance(value, list) and len(value) == 3 else quiz


def evaluate_quiz_answers(answers: list[str], quiz: list[dict[str, Any]]) -> dict[str, Any]:
    _tool("evaluate_quiz_answers")
    points = 0.0
    details: list[str] = []
    for index, question in enumerate(quiz):
        answer = answers[index].strip().lower() if index < len(answers) else ""
        keywords = [str(word).lower() for word in question.get("keywords", [])]
        matches = sum(1 for word in keywords if word in answer)
        coverage = matches / max(len(keywords), 1)
        length_bonus = 0.15 if len(answer.split()) >= 6 else 0
        item_score = min(1.0, coverage + length_bonus)
        points += item_score
        details.append(f"Q{index + 1}: {round(item_score * 10)}/10 relevance")
    score = round((points / max(len(quiz), 1)) * 10)
    if score >= 8:
        feedback = "Strong work. Your answers show a usable understanding of the topic."
    elif score >= 5:
        feedback = "You have the main idea, but some terms or explanations need more precision."
    else:
        feedback = "The answers need a stronger foundation. Review the lesson and try a concrete example."
    fallback = {"score": score, "feedback": feedback, "evaluation_details": details}
    return llm_client.json_response(
        task="Evaluate the answers against the quiz. Return an integer score from 0 to 10 and concise feedback.",
        context={"answers": answers, "quiz": quiz},
        fallback=fallback,
    )


def diagnose_weakness(answers: list[str], score: int, topic: str) -> dict[str, Any]:
    _tool("diagnose_weakness")
    combined = " ".join(answers).lower()
    if score >= 8:
        weakness, reason = "no_major_weakness", "The answers were accurate enough to continue."
    elif not combined.strip() or all(len(answer.split()) < 3 for answer in answers):
        weakness, reason = "shallow_answer", "The answers were too brief to demonstrate the underlying reasoning."
    elif topic == "Containers vs VMs" and not any(word in combined for word in ("kernel", "operating system", "guest")):
        weakness, reason = "terminology_confusion", "The answers did not clearly distinguish the operating-system boundary of containers and VMs."
    elif score < 5:
        weakness, reason = "weak_conceptual_understanding", "Several answers missed the central idea of the current topic."
    else:
        weakness, reason = "weak_practical_application", "The concepts were partly correct, but the scenario answer lacked a concrete application."
    fallback = {"weakness_type": weakness, "diagnosis_reason": reason}
    return llm_client.json_response(
        task="Classify the learner's main weakness using one allowed label.",
        context={
            "answers": answers,
            "score": score,
            "topic": topic,
            "allowed": ["terminology_confusion", "missing_prerequisite", "weak_conceptual_understanding", "weak_practical_application", "syntax_confusion", "shallow_answer", "no_major_weakness"],
        },
        fallback=fallback,
    )


def decide_next_best_action(score: int, weakness_type: str, current_topic: str) -> dict[str, Any]:
    _tool("decide_next_best_action")
    if weakness_type == "missing_prerequisite":
        decision, reason, action = "INSERT_PREREQUISITE", "A missing foundation blocks useful progress.", "Complete the inserted prerequisite lesson, then retry the topic."
    elif score >= 8:
        decision, reason, action = "MOVE_NEXT", "The score demonstrates sufficient understanding.", "Continue to the next topic in the plan."
    elif 5 <= score <= 7 and weakness_type == "terminology_confusion":
        decision, reason, action = "GIVE_ANALOGY", "A concrete analogy will clarify the confused terms.", f"Review an analogy for {current_topic}, then answer one check question."
    elif weakness_type == "weak_practical_application":
        decision, reason, action = "GIVE_HANDS_ON_TASK", "Practice is the shortest path from partial knowledge to application.", f"Complete a five-minute hands-on task for {current_topic}."
    elif score < 5:
        decision, reason, action = "RETEACH_SAME_TOPIC", "The score indicates the core concept is not stable yet.", f"Study a simpler explanation of {current_topic} and retry the quiz."
    else:
        decision, reason, action = "GENERATE_EXTRA_QUIZ", "A short check will confirm whether the gap is resolved.", "Answer one additional focused quiz."
    fallback = {"decision": decision, "decision_reason": reason, "next_action": action}
    return llm_client.json_response(
        task="Choose exactly one allowed next-best action based on score and weakness.",
        context={"score": score, "weakness_type": weakness_type, "current_topic": current_topic},
        fallback=fallback,
    )


def replan_learning_path(plan: list[str], current_topic: str, decision: str, weakness_type: str) -> list[str]:
    _tool("replan_learning_path")
    remaining = list(plan)
    try:
        current_index = remaining.index(current_topic)
    except ValueError:
        current_index = 0
    if decision == "MOVE_NEXT":
        updated = remaining[current_index + 1 :] or ["Goal review and next-level practice"]
    elif decision == "INSERT_PREREQUISITE":
        updated = ["Inserted prerequisite refresher", current_topic, *remaining[current_index + 1 :]]
    elif decision == "GIVE_ANALOGY" or weakness_type == "terminology_confusion":
        updated = [f"Revision: vocabulary for {current_topic}", current_topic, *remaining[current_index + 1 :]]
    elif decision == "GIVE_HANDS_ON_TASK":
        updated = [f"Hands-on exercise: {current_topic}", *remaining[current_index + 1 :]]
    else:
        updated = [f"Reteach: {current_topic}", f"Extra quiz: {current_topic}", *remaining[current_index + 1 :]]
    fallback = {"updated_plan": updated[:6]}
    result = llm_client.json_response(
        task="Adapt the remaining learning plan to the chosen decision.",
        context={"plan": plan, "current_topic": current_topic, "decision": decision, "weakness_type": weakness_type},
        fallback=fallback,
    )
    value = result.get("updated_plan", updated)
    return value[:6] if isinstance(value, list) and value else updated[:6]


def save_learning_session(state: dict[str, Any]) -> None:
    _tool("save_learning_session")
    with connection() as conn:
        conn.execute(
            """INSERT INTO learning_sessions
               (user_id, original_goal, adjusted_goal, skill_level, feasibility_status,
                selected_strategy, learning_plan_json, current_topic, current_lesson,
                quiz_json, autonomy_trace_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                state["user_id"], state["original_goal"], state["adjusted_goal"], state["skill_level"],
                state["feasibility_status"], state["selected_strategy"], json.dumps(state["learning_plan"]),
                state["learning_plan"][0], state["current_lesson"], json.dumps(state["quiz"]),
                json.dumps(state["autonomy_trace"]),
            ),
        )
        conn.execute(
            """INSERT INTO progress
               (user_id, goal, current_topic, last_score, weak_areas_json,
                next_recommended_topic, updated_plan_json, autonomy_trace_json, updated_at)
               VALUES (?, ?, ?, NULL, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(user_id) DO UPDATE SET
                 goal=excluded.goal, current_topic=excluded.current_topic, last_score=NULL,
                 weak_areas_json=excluded.weak_areas_json,
                 next_recommended_topic=excluded.next_recommended_topic,
                 updated_plan_json=excluded.updated_plan_json,
                 autonomy_trace_json=excluded.autonomy_trace_json, updated_at=CURRENT_TIMESTAMP""",
            (
                state["user_id"], state["adjusted_goal"], state["learning_plan"][0], json.dumps([]),
                state["learning_plan"][0], json.dumps(state["learning_plan"]), json.dumps(state["autonomy_trace"]),
            ),
        )


def save_quiz_result(state: dict[str, Any]) -> None:
    _tool("save_quiz_result")
    weak_areas = [] if state["weakness_type"] == "no_major_weakness" else [state["weakness_type"]]
    next_topic = state["updated_plan"][0] if state["updated_plan"] else state["current_topic"]
    with connection() as conn:
        conn.execute(
            """INSERT INTO quiz_results
               (user_id, answers_json, score, feedback, weakness_type, diagnosis_reason,
                decision, decision_reason, next_action)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                state["user_id"], json.dumps(state["answers"]), state["score"], state["feedback"],
                state["weakness_type"], state["diagnosis_reason"], state["decision"],
                state["decision_reason"], state["next_action"],
            ),
        )
        conn.execute(
            """UPDATE progress SET current_topic=?, last_score=?, weak_areas_json=?,
               next_recommended_topic=?, updated_plan_json=?, autonomy_trace_json=?,
               updated_at=CURRENT_TIMESTAMP WHERE user_id=?""",
            (
                state["current_topic"], state["score"], json.dumps(weak_areas), next_topic,
                json.dumps(state["updated_plan"]), json.dumps(state["autonomy_trace"]), state["user_id"],
            ),
        )


def get_user_progress(user_id: str) -> dict[str, Any] | None:
    _tool("get_user_progress")
    return progress_for(user_id)


def get_latest_learning_session(user_id: str) -> dict[str, Any] | None:
    _tool("get_latest_learning_session")
    return latest_session(user_id)

