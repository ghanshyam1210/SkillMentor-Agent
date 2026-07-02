import os
from typing import Any

import requests
import streamlit as st


API_URL = os.getenv("SKILLMENTOR_API_URL", "http://localhost:8000").rstrip("/")
USER_ID = "demo-user"

st.set_page_config(page_title="SkillMentor Agent", page_icon="🧭", layout="wide")


def api_request(method: str, path: str, **kwargs: Any) -> dict[str, Any] | None:
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=120, **kwargs)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        st.error(f"Backend request failed: {exc}")
        return None


def show_plan(items: list[str]) -> None:
    for index, item in enumerate(items, 1):
        st.markdown(f"{index}. {item}")


def show_trace(items: list[str]) -> None:
    if not items:
        st.info("Agent decisions will appear here after a workflow runs.")
        return
    for index, item in enumerate(items, 1):
        st.markdown(f"**{index}.** {item}")


with st.sidebar:
    st.header("Saved progress")
    if st.button("Refresh progress", use_container_width=True):
        st.session_state["progress"] = api_request("GET", f"/progress/{USER_ID}")
    if "progress" not in st.session_state:
        st.session_state["progress"] = api_request("GET", f"/progress/{USER_ID}")
    progress = st.session_state.get("progress")
    if progress:
        st.caption(USER_ID)
        st.write(f"**Goal:** {progress['goal']}")
        st.write(f"**Current topic:** {progress['current_topic']}")
        st.metric("Last score", "Not attempted" if progress["last_score"] is None else f"{progress['last_score']}/10")
        st.write(f"**Weak areas:** {', '.join(progress['weak_areas']) or 'None yet'}")
        st.write(f"**Next recommendation:** {progress['next_recommended_topic']}")
        with st.expander("Saved plan"):
            show_plan(progress["updated_plan"])
    else:
        st.caption("No saved session yet. Start a learning goal to create one.")

st.title("🧭 SkillMentor Agent")
st.caption("An autonomous learning coach that evaluates, plans, teaches, tests, diagnoses, and replans.")

with st.form("learning_goal"):
    goal = st.text_input("What do you want to learn?", "I want to learn Docker basics in 3 days")
    skill_level = st.selectbox("Current skill level", ["beginner", "intermediate", "advanced"])
    start_clicked = st.form_submit_button("Start Learning", type="primary")

if start_clicked:
    with st.spinner("The agent is evaluating your goal and building a plan..."):
        result = api_request(
            "POST",
            "/start-learning",
            json={"user_id": USER_ID, "goal": goal, "skill_level": skill_level},
        )
    if result:
        st.session_state["learning"] = result
        st.session_state.pop("evaluation", None)
        st.session_state["progress"] = api_request("GET", f"/progress/{USER_ID}")

learning = st.session_state.get("learning")
if learning:
    st.divider()
    st.header("Personalized learning path")
    left, right = st.columns(2)
    with left:
        st.write(f"**Original goal:** {learning['original_goal']}")
        st.write(f"**Adjusted goal:** {learning['adjusted_goal']}")
        st.write(f"**Feasibility:** `{learning['feasibility_status']}`")
        st.write(learning["feasibility_reason"])
    with right:
        st.write(f"**Prerequisites:** {', '.join(learning['prerequisites'])}")
        st.write(f"**Missing:** {', '.join(learning['missing_prerequisites']) or 'None'}")
        st.write(f"**Action:** {learning['prerequisite_action']}")
        st.write(f"**Strategy:** `{learning['selected_strategy']}` — {learning['strategy_reason']}")

    st.subheader("Learning plan")
    show_plan(learning["learning_plan"])
    st.subheader("First lesson")
    st.markdown(learning["current_lesson"])

    st.subheader("Quiz")
    with st.form("quiz_form"):
        answers: list[str] = []
        for index, question in enumerate(learning["quiz"], 1):
            st.markdown(f"**{index}. {question['question']}**  \n_{question.get('type', 'question').title()} question_")
            answers.append(st.text_area(f"Your answer {index}", key=f"answer_{index}"))
        submit_clicked = st.form_submit_button("Submit Quiz", type="primary")

    if submit_clicked:
        if any(not answer.strip() for answer in answers):
            st.warning("Please answer all three questions before submitting.")
        else:
            with st.spinner("The agent is evaluating, diagnosing, and replanning..."):
                evaluation = api_request(
                    "POST", "/submit-quiz", json={"user_id": USER_ID, "answers": answers}
                )
            if evaluation:
                st.session_state["evaluation"] = evaluation
                st.session_state["progress"] = api_request("GET", f"/progress/{USER_ID}")

evaluation = st.session_state.get("evaluation")
if evaluation:
    st.divider()
    st.header("Adaptive evaluation")
    metric, details = st.columns([1, 3])
    with metric:
        st.metric("Score", f"{evaluation['score']}/10")
    with details:
        st.write(f"**Feedback:** {evaluation['feedback']}")
        st.write(f"**Weakness type:** `{evaluation['weakness_type']}`")
        st.write(f"**Diagnosis:** {evaluation['diagnosis_reason']}")
    st.write(f"**Decision:** `{evaluation['decision']}`")
    st.write(f"**Why:** {evaluation['decision_reason']}")
    st.info(f"Next action: {evaluation['next_action']}")
    st.subheader("Updated plan")
    show_plan(evaluation["updated_plan"])

st.divider()
st.header("Agent Autonomy Trace")
trace = evaluation["autonomy_trace"] if evaluation else learning["autonomy_trace"] if learning else []
show_trace(trace)
