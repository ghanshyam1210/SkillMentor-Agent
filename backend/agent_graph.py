import logging
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

import tools

logger = logging.getLogger("skillmentor.graph")


class AgentState(TypedDict, total=False):
    user_id: str
    original_goal: str
    goal: str
    skill_level: str
    feasibility_status: str
    adjusted_goal: str
    feasibility_reason: str
    prerequisites: list[str]
    missing_prerequisites: list[str]
    prerequisite_action: str
    selected_strategy: str
    strategy_reason: str
    learning_plan: list[str]
    current_topic: str
    current_lesson: str
    quiz: list[dict[str, Any]]
    answers: list[str]
    score: int
    feedback: str
    weakness_type: str
    diagnosis_reason: str
    decision: str
    decision_reason: str
    next_action: str
    updated_plan: list[str]
    autonomy_trace: list[str]


def _node(name: str) -> None:
    logger.info("NODE  %s", name)


def goal_feasibility_evaluator(state: AgentState) -> dict[str, Any]:
    _node("goal_feasibility_evaluator")
    result = tools.evaluate_goal_feasibility(state["goal"], state["skill_level"])
    trace = [*state.get("autonomy_trace", []), (
        f"Goal feasibility: {result['feasibility_status']}. Adjusted goal from "
        f"'{state['goal']}' to '{result['adjusted_goal']}'. Reason: {result['feasibility_reason']}"
    )]
    return {**result, "autonomy_trace": trace}


def prerequisite_checker(state: AgentState) -> dict[str, Any]:
    _node("prerequisite_checker")
    result = tools.check_prerequisites(state["adjusted_goal"], state["skill_level"])
    missing = ", ".join(result["missing_prerequisites"]) or "none"
    trace = [*state["autonomy_trace"], f"Prerequisite check: missing={missing}. Action: {result['prerequisite_action']}"]
    return {**result, "autonomy_trace": trace}


def learning_strategy_selector(state: AgentState) -> dict[str, Any]:
    _node("learning_strategy_selector")
    result = tools.select_learning_strategy(
        state["adjusted_goal"], state["skill_level"], state["feasibility_status"], state["missing_prerequisites"]
    )
    trace = [*state["autonomy_trace"], f"Strategy selected: {result['selected_strategy']}. Reason: {result['strategy_reason']}"]
    return {**result, "autonomy_trace": trace}


def learning_plan_generator(state: AgentState) -> dict[str, Any]:
    _node("learning_plan_generator")
    plan = tools.generate_learning_plan(state["adjusted_goal"], state["selected_strategy"], state["missing_prerequisites"])
    trace = [*state["autonomy_trace"], f"Plan created with {len(plan)} ordered topics; first topic: {plan[0]}."]
    return {"learning_plan": plan, "current_topic": plan[0], "autonomy_trace": trace}


def tutor_agent(state: AgentState) -> dict[str, Any]:
    _node("tutor_agent")
    return {"current_lesson": tools.generate_lesson(state["current_topic"], state["skill_level"])}


def quiz_generator(state: AgentState) -> dict[str, Any]:
    _node("quiz_generator")
    return {"quiz": tools.generate_quiz(state["current_topic"])}


def save_session(state: AgentState) -> dict[str, Any]:
    _node("save_session")
    trace = [*state["autonomy_trace"], "Memory update: learning session, plan, lesson, and quiz saved to SQLite."]
    tools.save_learning_session({**state, "autonomy_trace": trace})
    return {"autonomy_trace": trace}


def evaluate_answers(state: AgentState) -> dict[str, Any]:
    _node("evaluate_answers")
    return tools.evaluate_quiz_answers(state["answers"], state["quiz"])


def weakness_diagnoser(state: AgentState) -> dict[str, Any]:
    _node("weakness_diagnoser")
    result = tools.diagnose_weakness(state["answers"], int(state["score"]), state["current_topic"])
    trace = [*state.get("autonomy_trace", []), f"Weakness diagnosed: {result['weakness_type']}. Reason: {result['diagnosis_reason']}"]
    return {**result, "autonomy_trace": trace}


def next_best_action_decider(state: AgentState) -> dict[str, Any]:
    _node("next_best_action_decider")
    result = tools.decide_next_best_action(int(state["score"]), state["weakness_type"], state["current_topic"])
    trace = [*state["autonomy_trace"], f"Next-best-action decision: {result['decision']}. Reason: {result['decision_reason']}"]
    return {**result, "autonomy_trace": trace}


def plan_replanner(state: AgentState) -> dict[str, Any]:
    _node("plan_replanner")
    updated = tools.replan_learning_path(
        state["learning_plan"], state["current_topic"], state["decision"], state["weakness_type"]
    )
    trace = [*state["autonomy_trace"], f"Plan replanned after {state['decision']}: {' -> '.join(updated)}"]
    return {"updated_plan": updated, "autonomy_trace": trace}


def update_progress(state: AgentState) -> dict[str, Any]:
    _node("update_progress")
    trace = [*state["autonomy_trace"], f"Memory update: quiz score {state['score']}/10 and adapted plan saved to SQLite."]
    tools.save_quiz_result({**state, "autonomy_trace": trace})
    return {"autonomy_trace": trace}


def _compile_start_graph():
    graph = StateGraph(AgentState)
    nodes = [
        ("goal_feasibility_evaluator", goal_feasibility_evaluator),
        ("prerequisite_checker", prerequisite_checker),
        ("learning_strategy_selector", learning_strategy_selector),
        ("learning_plan_generator", learning_plan_generator),
        ("tutor_agent", tutor_agent),
        ("quiz_generator", quiz_generator),
        ("save_session", save_session),
    ]
    for name, function in nodes:
        graph.add_node(name, function)
    graph.add_edge(START, nodes[0][0])
    for (source, _), (target, _) in zip(nodes, nodes[1:]):
        graph.add_edge(source, target)
    graph.add_edge(nodes[-1][0], END)
    return graph.compile()


def _compile_quiz_graph():
    graph = StateGraph(AgentState)
    nodes = [
        ("evaluate_answers", evaluate_answers),
        ("weakness_diagnoser", weakness_diagnoser),
        ("next_best_action_decider", next_best_action_decider),
        ("plan_replanner", plan_replanner),
        ("update_progress", update_progress),
    ]
    for name, function in nodes:
        graph.add_node(name, function)
    graph.add_edge(START, nodes[0][0])
    for (source, _), (target, _) in zip(nodes, nodes[1:]):
        graph.add_edge(source, target)
    graph.add_edge(nodes[-1][0], END)
    return graph.compile()


start_learning_graph = _compile_start_graph()
quiz_evaluation_graph = _compile_quiz_graph()

