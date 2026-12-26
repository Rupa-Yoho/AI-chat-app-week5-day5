# AI Chat Application (Week 5 Day 5)

A chat app with streaming replies, PostgreSQL history, API key auth and rate limiting.

## Architecture
```
Browser (frontend/index.html)
      | HTTP + X-API-Key, streamed reply
FastAPI (app/) ---> OpenRouter LLM
      |
PostgreSQL (sessions, messages, usage_log)
```

| File | Purpose |
|---|---|
| app/main.py | App and CORS |
| app/routes.py | Session routes |
| app/chat.py | Streaming chat and usage |
| app/auth.py | API key check |
| app/memory.py | Sliding window |
| app/ratelimit.py | 20 messages per hour |
| app/llm.py | LLM call with retries |

## Setup
Requirements: Python 3.12, PostgreSQL. Create two databases: `chatdb` and `chatdb_test`.

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

## .env.example
```
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/chatdb
API_KEYS=your-app-key
LLM_API_KEY=your-openrouter-key
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=openrouter/free
CORS_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
SYSTEM_PROMPT=You are a helpful assistant.
MAX_HISTORY_TOKENS=3000
RATE_LIMIT_PER_HOUR=20
INPUT_PRICE_PER_1M=0
OUTPUT_PRICE_PER_1M=0
```

## Run
```powershell
uvicorn app.main:app --reload # terminal 1: backend
python -m http.server 5500 -d frontend # terminal 2: frontend
```
Open http://localhost:5500 and enter your app key in Settings.

## API
All routes need the `X-API-Key` header.

| Method and path | Purpose |
|---|---|
| POST /sessions | Create a session |
| GET /sessions | List sessions |
| GET /sessions/{id}/messages | Chat history |
| DELETE /sessions/{id} | Delete a session |
| POST /sessions/{id}/chat | Send a message (streamed reply) |
| GET /sessions/{id}/usage | Usage for one session |
| GET /usage | Usage for your API key |

## Tests
Tests delete all tables, so use the test database.

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/chatdb_test"
pytest --cov=app
```
Result: 17 tests passed, 99% coverage.

## If the LLM is down
The app tries 3 times, then shows a friendly error. A partial answer is saved if the stream breaks.

## Cost control
Rate limit, sliding window, 8000 character message limit and usage tracking.