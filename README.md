# AI Email Assistant

An autonomous, multi-agent AI email assistant built with **FastAPI**, **LangGraph**, **PostgreSQL**, and **ChromaDB**. It reads Gmail, classifies and prioritizes emails, drafts replies, schedules meetings, sets reminders, and learns user preferences over time — with every outbound action gated behind explicit user approval.

## Architecture

```
Master Agent
   │
   ├─ Email Reader Agent        → fetches & parses unread Gmail messages
   ├─ Intent Classifier Agent   → categorizes email (interview, assignment, spam, ...)
   ├─ Spam Detection Agent      → heuristic + LLM spam/phishing filter
   ├─ Priority Agent            → low / medium / high / urgent
   ├─ Sentiment Agent           → detects sender's emotional tone
   ├─ Notification Agent        → one-line summary for the dashboard
   ├─ Reply Generator Agent     → drafts a reply (never auto-sends)
   ├─ Calendar Agent            → detects meetings, checks conflicts, proposes events
   ├─ Reminder Agent            → detects deadlines, proposes reminders
   └─ Memory Agent              → loads/persists long-term user preferences
```

The pipeline is a compiled **LangGraph** `StateGraph` (`app/agents/graph.py`). Spam emails short-circuit after the Spam Detection node — no reply/calendar/reminder agents run on them.

Every reply, calendar event, or reminder an agent produces is stored as an `AgentAction` with `status=PROPOSED`. Nothing is sent, scheduled, or deleted until the user calls `POST /agents/actions/{id}/approve`.

## Tech Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Backend | FastAPI (async) |
| Frontend | Streamlit (MVP) |
| Database | PostgreSQL + SQLAlchemy (async) |
| Auth | Google OAuth2, encrypted tokens (Fernet), JWT sessions |
| LLM | OpenAI GPT or Google Gemini (swap via `LLM_PROVIDER`) |
| Agent Framework | LangGraph |
| Short-term memory | Redis |
| Long-term memory | ChromaDB (vector) + PostgreSQL (`user_preferences`) |
| Deployment | Docker / docker-compose |

## Folder Structure

```
ai-email-assistant/
├── app/
│   ├── main.py                  # FastAPI entrypoint
│   ├── core/                    # config, logging, security
│   ├── db/                      # SQLAlchemy models, session, base
│   ├── schemas/                 # Pydantic contracts
│   ├── services/                # Gmail, Calendar, Tasks, Auth, LLM clients
│   ├── agents/                  # all 10 agents + LangGraph wiring + master agent
│   ├── memory/                  # vector store (Chroma) + short-term (Redis)
│   ├── api/routes/               # auth, emails, agents, dashboard, calendar
│   └── utils/                   # exceptions, helpers
├── frontend/
│   └── streamlit_app.py         # MVP dashboard UI
├── tests/                       # pytest unit tests
├── scripts/                     # one-off utility scripts
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

## Setup

### 1. Clone & configure environment

```bash
cp .env.example .env
python scripts/generate_fernet_key.py   # paste output into FERNET_KEY
```

Fill in `.env` with:
- `OPENAI_API_KEY` (or `GEMINI_API_KEY` and set `LLM_PROVIDER=gemini`)
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` from [Google Cloud Console](https://console.cloud.google.com/) (enable Gmail API, Calendar API, Tasks API)
- `APP_SECRET_KEY` — any long random string

### 2. Run with Docker (recommended)

```bash
docker compose up --build
```

- API: http://localhost:8000/docs
- Streamlit dashboard: http://localhost:8501

### 3. Run locally without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# requires local Postgres + Redis running, matching DATABASE_URL / REDIS_URL
uvicorn app.main:app --reload

# in a second terminal
streamlit run frontend/streamlit_app.py
```

### 4. Run tests

```bash
pytest
```

## Core API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/auth/google/login` | Start Google OAuth2 consent flow |
| GET | `/auth/google/callback` | OAuth2 callback, issues session cookie |
| POST | `/emails/sync` | Fetch unread emails, run the agent pipeline |
| GET | `/emails/` | List processed emails |
| GET | `/emails/{id}` | Get full email + suggested reply |
| GET | `/agents/actions/` | List pending AI-proposed actions |
| POST | `/agents/actions/{id}/approve` | Approve & execute an action |
| POST | `/agents/actions/{id}/reject` | Reject a proposed action |
| GET | `/dashboard/summary` | Inbox summary (last 24h) |
| GET | `/dashboard/briefing` | Daily briefing |
| POST | `/calendar/events` | Manually create a calendar event |

## Security Notes

- OAuth tokens are encrypted at rest with Fernet before being stored in PostgreSQL.
- Sessions use short-lived signed JWTs in an `httponly` cookie.
- The Reply Generator, Calendar, and Reminder agents only ever **propose** actions — sending email, creating events, and deleting anything always requires explicit user approval via the `/agents/actions` endpoints.
- The Memory Agent refuses to persist a hardcoded blocklist of sensitive preference keys (passwords, SSNs, financial/health data).

## Extending the System

This skeleton is intentionally modular so you can extend it:

- **New agent**: subclass `BaseAgent` in `app/agents/`, add a node + edge in `app/agents/graph.py`.
- **New integration** (Slack, Notion, WhatsApp, etc.): add a service in `app/services/`, then wire a new agent or route that calls it.
- **Swap the LLM provider**: change `LLM_PROVIDER` in `.env` — `LLMService` handles the rest.
- **Background polling**: add a scheduler (e.g. APScheduler or Celery beat) that periodically calls the same logic as `POST /emails/sync`.

## Status

This is a foundational, production-structured implementation covering the core pipeline (reading → classification → prioritization → spam filtering → sentiment → summarization → reply drafting → meeting/reminder detection → memory). Bonus features from the original spec (Slack/Discord/Notion/WhatsApp/Telegram integrations, voice assistant, smart follow-ups, relationship analysis) are not yet implemented — the architecture is designed so each can be added as a new service + agent without touching existing code.
