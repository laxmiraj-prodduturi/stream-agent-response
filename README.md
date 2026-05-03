# LangGraph Streaming Agent

Production-grade example of streaming LLM responses in real time using **LangGraph**, **FastAPI** (SSE), and **Streamlit**.

## Architecture

```
Streamlit UI  ──POST /chat/stream──▶  FastAPI  ──astream_events──▶  LangGraph Agent
                  (httpx SSE)                                        planner → retriever → final
```

Each LangGraph node emits `progress` events as it runs. The final node streams LLM tokens back token-by-token via `on_chat_model_stream`.

## Quick Start

**1. Install dependencies**
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

**2. Set your OpenAI key**
```bash
cp .env.example .env
# edit .env and set OPENAI_API_KEY=sk-...
```

**3. Start the API server** (Terminal 1)
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**4. Start the Streamlit UI** (Terminal 2)
```bash
streamlit run app/services/streamlit_app.py
```

Open **http://localhost:8501**, type a question, and watch the agent stream its response.

## SSE Event Protocol

Every `data:` line from `POST /chat/stream` is a JSON object:

| `type`     | Fields                          | Description                        |
|------------|---------------------------------|------------------------------------|
| `progress` | `node`, `message`               | A graph node started or finished   |
| `token`    | `content`                       | One LLM output token               |
| `error`    | `message`                       | Stream-level error (agent failed)  |
| `done`     | —                               | Stream is complete                 |

## API

Interactive docs at **http://localhost:8000/docs**

| Method | Path            | Description                    |
|--------|-----------------|--------------------------------|
| GET    | `/health`       | Health check                   |
| POST   | `/chat/stream`  | Stream agent response (SSE)    |
| POST   | `/users/`       | Register a user                |
| GET    | `/users/{id}`   | Get a user by ID               |

## Project Structure

```
├── main.py                      # FastAPI app — CORS, middleware, routers
├── app/
│   ├── config.py                # Settings via pydantic-settings (.env)
│   ├── logging_config.py        # structlog setup
│   ├── schemas/
│   │   ├── chat.py              # ChatRequest, StreamEvent
│   │   └── user.py              # User model
│   └── services/
│       ├── api.py               # /health + /chat/stream router
│       ├── graph_app1.py        # LangGraph agent (planner→retriever→final)
│       ├── user_service.py      # /users router
│       └── streamlit_app.py     # Streamlit UI client
├── tests/
│   ├── test_chat.py             # SSE endpoint tests
│   └── test_users.py            # User endpoint tests
├── .env.example                 # Environment variable template
└── requirements.txt
```

## Running Tests

```bash
pytest -v
```

## Configuration

All settings are read from `.env` (see `.env.example`):

| Variable            | Default           | Required |
|---------------------|-------------------|----------|
| `OPENAI_API_KEY`    | —                 | Yes      |
| `MODEL_NAME`        | `gpt-4o-mini`     | No       |
| `MODEL_TEMPERATURE` | `0.0`             | No       |
| `API_PORT`          | `8000`            | No       |
| `API_BASE_URL`      | `http://127.0.0.1:8000` | No |
| `LOG_LEVEL`         | `INFO`            | No       |
| `ENVIRONMENT`       | `development`     | No       |
