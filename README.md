# SkillMentor Agent

SkillMentor Agent is a small, runnable Agentic AI demo. A learner provides a goal, and the agent evaluates its feasibility, checks prerequisites, chooses a strategy, builds a plan, teaches the first topic, generates and evaluates a quiz, diagnoses weakness, chooses the next best action, replans, and saves progress.

It runs without an API key in deterministic mock mode. Add any OpenAI-compatible provider through environment variables to enhance the generated decisions and content.

## Why this is Agentic AI

This is not a single chatbot prompt. Two LangGraph workflows coordinate specialized decision nodes and explicit tools. The system maintains state across nodes, persists memory in SQLite, evaluates learner evidence, and changes its next action and remaining plan based on the quiz result.

Autonomy exists in four visible places:

- Goal scope is accepted, narrowed, or rewritten after a feasibility decision.
- Prerequisite gaps change the plan and strategy.
- Quiz evidence is classified into a weakness type.
- A next-best-action policy changes the remaining learning path.

Every important choice is appended to the UI's **Agent Autonomy Trace**.

## Architecture

```text
Streamlit UI (:8501)
        |
        v
FastAPI (:8000)
   |          |
   v          v
Start graph   Quiz evaluation graph
   |          |
   +---- tools.py ---- OpenAI-compatible LLM (optional)
             |
             +-------- SQLite memory
```

## LangGraph workflows

```text
start_learning_graph
START -> goal_feasibility_evaluator -> prerequisite_checker
      -> learning_strategy_selector -> learning_plan_generator
      -> tutor_agent -> quiz_generator -> save_session -> END

quiz_evaluation_graph
START -> evaluate_answers -> weakness_diagnoser
      -> next_best_action_decider -> plan_replanner
      -> update_progress -> END
```

The graph nodes call the separate functions in `backend/tools.py`; console logs show each `NODE` and `TOOL` as it executes.

## Folder structure

```text
SkillMentor-Agent/
├── backend/
│   ├── main.py             # FastAPI endpoints
│   ├── agent_graph.py      # Two compiled LangGraph workflows
│   ├── tools.py            # Agent tools and decision policies
│   ├── db.py               # SQLite setup and reads
│   ├── models.py           # API request/response models
│   ├── llm.py              # OpenAI-compatible client + mock mode
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app.py              # Streamlit UI
│   └── requirements.txt
└── README.md
```

The SQLite file `backend/skillmentor.db` is created automatically on backend startup.

## Setup and run on Windows

Use two PowerShell terminals.

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the UI at `http://localhost:8501` or Swagger at `http://localhost:8000/docs`.

## Optional live LLM

Copy `backend/.env.example` to `backend/.env` and set:

```dotenv
LLM_API_KEY=your-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

For OpenRouter, use `https://openrouter.ai/api/v1` and a supported OpenRouter model. For Groq, use `https://api.groq.com/openai/v1` and a supported Groq model. Model availability changes, so choose a model currently offered by your provider. If `LLM_API_KEY` is empty or absent, the deterministic mock implementation is used automatically.

## API examples

Start a session:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/start-learning `
  -ContentType 'application/json' `
  -Body '{"user_id":"demo-user","goal":"I want to learn Docker basics in 3 days","skill_level":"beginner"}'
```

Submit the three answers shown in the returned quiz:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/submit-quiz `
  -ContentType 'application/json' `
  -Body '{"user_id":"demo-user","answers":["A container shares the host kernel while a VM has a guest OS","It does not boot a full guest operating system","Package the app and dependencies in a container image for consistency"]}'
```

Read saved progress:

```powershell
Invoke-RestMethod http://localhost:8000/progress/demo-user
```

## Sample demo flow

1. Start with `I want to learn Docker basics in 3 days` as a beginner. The mock agent marks it realistic, selects `concept_first`, teaches **Containers vs VMs**, and creates three questions.
2. Submit strong answers. The agent scores them highly and moves to the next topic.
3. Start again with `I want to master Kubernetes in 1 day`. The agent narrows the goal to fundamentals, inserts container/Docker prerequisites, and uses a crash-course strategy.
4. Submit vague answers such as `not sure`. The agent diagnoses a shallow or conceptual weakness, reteaches/revises the topic, and persists the updated plan.

## SQLite memory

The database creates the requested tables automatically:

- `learning_sessions`: original and adjusted goals, strategy, plan, current lesson/quiz, and trace.
- `quiz_results`: answers, score, diagnosis, decision, and next action.
- `progress`: the latest user state and adapted plan.

## Future enhancements

- Conditional graph branches for multiple teaching interventions.
- Richer rubric-based evaluation and provider-specific structured outputs.
- Spaced-repetition scheduling and multiple quiz attempts.
- Human approval before major goal replanning.
- Behavioral evaluation datasets and tracing dashboards.
