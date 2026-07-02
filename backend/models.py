from typing import Any, Literal

from pydantic import BaseModel, Field


class StartLearningRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=100)
    goal: str = Field(min_length=3, max_length=1000)
    skill_level: Literal["beginner", "intermediate", "advanced"] = "beginner"


class SubmitQuizRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=100)
    answers: list[str] = Field(min_length=1)


class StartLearningResponse(BaseModel):
    original_goal: str
    feasibility_status: str
    adjusted_goal: str
    feasibility_reason: str
    prerequisites: list[str]
    missing_prerequisites: list[str]
    prerequisite_action: str
    selected_strategy: str
    strategy_reason: str
    learning_plan: list[str]
    current_lesson: str
    quiz: list[dict[str, Any]]
    autonomy_trace: list[str]


class QuizEvaluationResponse(BaseModel):
    score: int
    feedback: str
    weakness_type: str
    diagnosis_reason: str
    decision: str
    decision_reason: str
    next_action: str
    updated_plan: list[str]
    autonomy_trace: list[str]


class ProgressResponse(BaseModel):
    user_id: str
    goal: str
    current_topic: str
    last_score: int | None
    weak_areas: list[str]
    next_recommended_topic: str
    updated_plan: list[str]

