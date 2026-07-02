import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agent_graph import quiz_evaluation_graph, start_learning_graph
from db import init_db
from models import (
    ProgressResponse,
    QuizEvaluationResponse,
    StartLearningRequest,
    StartLearningResponse,
    SubmitQuizRequest,
)
from tools import get_latest_learning_session, get_user_progress

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("skillmentor.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    logger.info("SkillMentor database initialized")
    yield


app = FastAPI(title="SkillMentor Agent API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/start-learning", response_model=StartLearningResponse)
def start_learning(request: StartLearningRequest) -> dict:
    logger.info("Starting learning workflow for user_id=%s", request.user_id)
    state = start_learning_graph.invoke(
        {
            "user_id": request.user_id,
            "original_goal": request.goal,
            "goal": request.goal,
            "skill_level": request.skill_level,
            "autonomy_trace": [],
        }
    )
    return state


@app.post("/submit-quiz", response_model=QuizEvaluationResponse)
def submit_quiz(request: SubmitQuizRequest) -> dict:
    session = get_latest_learning_session(request.user_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Start a learning session before submitting a quiz.")
    quiz = session["quiz"]
    if len(request.answers) != len(quiz):
        raise HTTPException(status_code=422, detail=f"Submit exactly {len(quiz)} answers.")
    logger.info("Starting quiz evaluation workflow for user_id=%s", request.user_id)
    state = quiz_evaluation_graph.invoke(
        {
            "user_id": request.user_id,
            "goal": session["adjusted_goal"],
            "learning_plan": session["learning_plan"],
            "current_topic": session["current_topic"],
            "quiz": quiz,
            "answers": request.answers,
            "autonomy_trace": session["autonomy_trace"],
        }
    )
    return state


@app.get("/progress/{user_id}", response_model=ProgressResponse)
def progress(user_id: str) -> dict:
    saved = get_user_progress(user_id)
    if saved is None:
        raise HTTPException(status_code=404, detail="No learning progress found for this user.")
    return {"user_id": user_id, **saved}

