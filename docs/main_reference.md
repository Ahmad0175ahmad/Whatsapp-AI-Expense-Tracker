# WhatsApp AI Expense Tracker — Master Reference

> **Stack:** Python 3.14 · FastAPI · Groq API (LLaMA 3.3) · Meta WhatsApp Cloud API · SQLite + SQLAlchemy
> **This file is the single source of truth. Every module must follow the structure and conventions defined here.**

---

## 1. Project Purpose

A personal WhatsApp bot that:
- Accepts natural-language expense messages ("Spent 1200 on groceries")
- Uses Groq AI to extract amount, category, and date
- Persists records in a local SQLite database
- Returns formatted confirmations and monthly/daily/weekly reports
- Sends an automated daily summary every evening via APScheduler

---

## 2. Full Architecture Flow

```
User (WhatsApp phone)
        │
        │ sends text message
        ▼
Meta WhatsApp Cloud API
        │
        │ POST /webhook  (JSON payload)
        ▼
FastAPI — app/main.py
        │
        ├─ GET /webhook  ← Meta webhook verification (one-time)
        │
        └─ POST /webhook
                │
                │ extracts phone + message text
                ▼
        app/handler.py  (async orchestrator)
                │
                ├──▶ app/ai_processor.py
                │         │  Groq LLaMA 3.3-70b
                │         │  Returns: intent + entities (JSON)
                │         ▼
                │    parsed dict
                │
                ├──▶ app/database.py
                │         │  SQLAlchemy + SQLite
                │         │  save / query / delete expenses
                │         ▼
                │    ORM objects
                │
                ├──▶ app/reports.py
                │         │  pure formatting functions
                │         │  Returns: WhatsApp-safe string
                │         ▼
                │    reply string
                │
                └──▶ app/whatsapp.py
                          │  Meta Graph API  (httpx)
                          │  POST /messages
                          ▼
                    Message delivered to user


APScheduler (inside main.py lifespan)
        │
        │ every day at 21:00 PKT (16:00 UTC)
        ▼
app/scheduler.py
        │  queries all users' today expenses
        └──▶ app/whatsapp.py  → sends daily summary
```

---

## 3. Directory Structure

```
whatsapp-expense-bot/
│
├── app/                          ← all application source code
│   ├── __init__.py               ← empty, marks package
│   ├── main.py                   ← MODULE 7: FastAPI app, webhook endpoints, lifespan
│   ├── handler.py                ← MODULE 5: message orchestrator (routing logic)
│   ├── ai_processor.py           ← MODULE 2: Groq NLP (intent + entity extraction)
│   ├── database.py               ← MODULE 1: SQLAlchemy models + all CRUD helpers
│   ├── reports.py                ← MODULE 4: pure text formatters for reports
│   ├── whatsapp.py               ← MODULE 3: Meta Graph API sender (httpx)
│   └── scheduler.py              ← MODULE 6: APScheduler daily summary job
│
├── tests/                        ← pytest test suite (one file per module)
│   ├── __init__.py
│   ├── test_database.py          ← tests for MODULE 1
│   ├── test_ai_processor.py      ← tests for MODULE 2
│   ├── test_whatsapp.py          ← tests for MODULE 3
│   ├── test_reports.py           ← tests for MODULE 4
│   ├── test_handler.py           ← tests for MODULE 5
│   ├── test_scheduler.py         ← tests for MODULE 6
│   └── test_main.py              ← integration tests for MODULE 7
│
├── docs/
│   ├── main_reference.md         ← THIS FILE
│   └── prompt.md                 ← build prompts + test code per module
│
├── .env                          ← secrets (never commit)
├── .env.example                  ← template (safe to commit)
├── .gitignore
├── requirements.txt
└── README.md
```

### Build Order (strict — each module depends on the one before)

```
MODULE 1: database.py       ← no internal dependencies
MODULE 2: ai_processor.py  ← no internal dependencies
MODULE 3: whatsapp.py      ← no internal dependencies
MODULE 4: reports.py       ← imports database.py (Expense type only)
MODULE 5: handler.py       ← imports 1, 2, 3, 4
MODULE 6: scheduler.py     ← imports 1, 3, 4
MODULE 7: main.py          ← imports 5, 6
```

---

## 4. Environment Variables

All secrets live in `.env`. Never hard-code any of these values.

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | ✅ | From console.groq.com |
| `META_ACCESS_TOKEN` | ✅ | Permanent token from Meta Developer Console |
| `META_PHONE_NUMBER_ID` | ✅ | Phone Number ID from Meta App dashboard |
| `META_VERIFY_TOKEN` | ✅ | Any secret string you choose — used to verify webhook |
| `DATABASE_URL` | optional | Defaults to `sqlite:///./expenses.db` |

### `.env.example`
```
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxx
META_ACCESS_TOKEN=EAAxxxxxxxxxxxxxxxxxxxxxxxxx
META_PHONE_NUMBER_ID=1234567890123456
META_VERIFY_TOKEN=my_secret_verify_token_2025
DATABASE_URL=sqlite:///./expenses.db
```

---

## 5. Database Schema

**Engine:** SQLite (file: `expenses.db` in project root)
**ORM:** SQLAlchemy 2.x (DeclarativeBase style)

### Table: `users`

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, autoincrement | Internal ID |
| `phone` | VARCHAR | UNIQUE, NOT NULL, indexed | E.164 format e.g. `923001234567` |
| `budget` | FLOAT | nullable | Monthly budget in local currency |
| `currency` | VARCHAR | default `"Rs"` | Display currency prefix |
| `created` | DATETIME | default utcnow | Row creation timestamp |

### Table: `expenses`

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, autoincrement | Internal ID |
| `user_id` | INTEGER | FK → users.id, NOT NULL | Owner |
| `amount` | FLOAT | NOT NULL | Expense amount |
| `category` | VARCHAR | NOT NULL | One of the 10 categories |
| `description` | VARCHAR | nullable | Short label e.g. "lunch", "petrol" |
| `expense_date` | DATE | default today | Date of the expense |
| `created` | DATETIME | default utcnow | Row insertion timestamp |

### Relationships

- `User` → `Expense`: one-to-many, `cascade="all, delete"`

### Valid Categories (canonical list — used in both DB and AI prompt)

```python
CATEGORIES = [
    "Groceries",
    "Food & Dining",
    "Transport",
    "Utilities",
    "Shopping",
    "Health",
    "Entertainment",
    "Education",
    "Rent",
    "Other",
]
```

---

## 6. Module Specifications

### MODULE 1 — `app/database.py`

**Responsibility:** All database concerns. No business logic, no formatting.

**Exports (functions other modules import):**

| Function | Signature | Returns |
|---|---|---|
| `init_db` | `() → None` | creates tables if not exist |
| `get_db` | `() → Session` | returns a new SQLAlchemy Session |
| `get_or_create_user` | `(db, phone: str) → User` | upserts a User row |
| `save_expense` | `(db, user, amount, category, description, expense_date) → Expense` | inserts row |
| `get_monthly_expenses` | `(db, user, year: int, month: int) → list[Expense]` | all expenses in month |
| `get_today_expenses` | `(db, user) → list[Expense]` | expenses for today |
| `get_week_expenses` | `(db, user) → list[Expense]` | expenses since Monday |
| `delete_last_expense` | `(db, user) → bool` | deletes most recent, returns True if found |
| `set_user_budget` | `(db, user, amount: float) → None` | updates budget field |
| `get_all_users` | `(db) → list[User]` | all users (for scheduler) |

**SQLite date filtering:** Use `strftime` via SQLAlchemy `func` — do NOT use raw `text()` for portability.

---

### MODULE 2 — `app/ai_processor.py`

**Responsibility:** All Groq AI calls. Returns structured Python dicts. Never touches DB or WhatsApp.

**Groq model:** `llama-3.3-70b-versatile`
**Groq package:** `groq` (official SDK)
**Temperature:** `0.1` (deterministic output)
**Max tokens:** `400`

**Intents (string constants defined in this module):**

```python
INTENT_EXPENSE  = "add_expense"
INTENT_REPORT   = "monthly_report"
INTENT_TODAY    = "today_summary"
INTENT_WEEK     = "week_summary"
INTENT_QUERY    = "custom_query"
INTENT_UNDO     = "undo"
INTENT_BUDGET   = "set_budget"
INTENT_HELP     = "help"
INTENT_UNKNOWN  = "unknown"
```

**Exports:**

| Function | Signature | Returns |
|---|---|---|
| `parse_message` | `(message: str) → dict` | structured intent dict |
| `answer_custom_query` | `(query: str, expenses_text: str) → str` | natural language answer |

**`parse_message` return shapes:**

```python
# add_expense
{"intent": "add_expense", "amount": 1200.0, "category": "Groceries",
 "description": "groceries", "date": "2025-05-13", "confidence": 0.95}

# set_budget
{"intent": "set_budget", "amount": 20000.0}

# custom_query
{"intent": "custom_query", "query": "how much on food this week?"}

# all others
{"intent": "monthly_report"}   # or today_summary, week_summary, undo, help, unknown
```

**Error handling:** Catch `json.JSONDecodeError` and all Groq exceptions → return `{"intent": "unknown"}`. Never raise.

---

### MODULE 3 — `app/whatsapp.py`

**Responsibility:** Send WhatsApp messages via Meta Graph API. Single public function.

**Meta API endpoint:** `POST https://graph.facebook.com/v18.0/{PHONE_NUMBER_ID}/messages`

**HTTP client:** `httpx` (sync, since called from async context via `asyncio.to_thread` if needed — but direct httpx.post is fine in FastAPI background tasks)

**Exports:**

| Function | Signature | Returns |
|---|---|---|
| `send_whatsapp` | `(to_phone: str, message: str) → None` | None (logs errors, never raises) |

**Payload structure:**
```python
{
    "messaging_product": "whatsapp",
    "recipient_type": "individual",
    "to": to_phone,         # E.164 without '+', e.g. "923001234567"
    "type": "text",
    "text": {"body": message, "preview_url": False}
}
```

**Headers:**
```python
{
    "Authorization": f"Bearer {META_ACCESS_TOKEN}",
    "Content-Type": "application/json"
}
```

**Error handling:** Catch all `httpx.HTTPError` → log full response body + status, return None.

---

### MODULE 4 — `app/reports.py`

**Responsibility:** Pure formatting functions. No I/O, no DB, no API calls.
Only import: `from app.database import Expense` (for type hints).

**Category → emoji mapping** (defined in this module):
```python
CATEGORY_EMOJI = {
    "Groceries": "🛒", "Food & Dining": "🍽", "Transport": "⛽",
    "Utilities": "💡", "Shopping": "🛍", "Health": "💊",
    "Entertainment": "🎬", "Education": "📚", "Rent": "🏠", "Other": "📦",
}
```

**Exports:**

| Function | Signature | Returns |
|---|---|---|
| `format_expense_confirmation` | `(amount, category, description, expense_date, monthly_total, budget, currency) → str` | confirmation message |
| `format_monthly_report` | `(expenses, year, month, budget, currency, prev_total) → str` | full monthly breakdown |
| `format_today_summary` | `(expenses, currency) → str` | today's list |
| `format_week_summary` | `(expenses, currency) → str` | week grouped by day |
| `HELP_TEXT` | `str` constant | help message |

**Formatting rules:**
- Amounts formatted with thousands separator: `f"{amount:,.0f}"`
- Budget warning at ≥80%: `⚠️`, at ≥100%: `🚨`
- Section separator line: `━━━━━━━━━━━━━━`
- All functions return empty-state message if list is empty (never crash)

---

### MODULE 5 — `app/handler.py`

**Responsibility:** Orchestrates all modules for a single incoming message. The only module that imports from 1, 2, 3, and 4 together.

**Single public function:**

| Function | Signature | Returns |
|---|---|---|
| `handle_message` | `async (phone: str, message: str) → None` | None |

**Routing logic (pseudocode):**
```
parse_message(message) → intent dict
open DB session
get_or_create_user(phone)

INTENT_EXPENSE   → validate amount > 0 → save_expense → format_confirmation → send
INTENT_REPORT    → get_monthly_expenses(this month) → get_monthly_expenses(last month) → format_report → send
INTENT_TODAY     → get_today_expenses → format_today → send
INTENT_WEEK      → get_week_expenses → format_week → send
INTENT_QUERY     → get_monthly_expenses → build expenses_text → answer_custom_query → send
INTENT_UNDO      → delete_last_expense → send "deleted" or "nothing to delete"
INTENT_BUDGET    → validate amount > 0 → set_user_budget → send confirmation with % used
INTENT_HELP      → send HELP_TEXT
INTENT_UNKNOWN   → send "I didn't understand" hint
exception        → log → send "⚠️ Something went wrong"

always: db.close() in finally block
```

---

### MODULE 6 — `app/scheduler.py`

**Responsibility:** Defines the daily summary coroutine run by APScheduler.

**Exports:**

| Function | Signature | Returns |
|---|---|---|
| `send_daily_summaries` | `async () → None` | None |

**Logic:**
1. Open DB session
2. Get all users
3. For each user: get today's expenses
4. If list is not empty: send formatted today summary with evening header
5. Log counts, handle per-user errors individually (one failure must not stop others)
6. Always close DB in finally

---

### MODULE 7 — `app/main.py`

**Responsibility:** FastAPI app definition, webhook endpoints, and application lifespan.

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| `GET` | `/webhook` | Meta webhook verification (returns `hub.challenge` as plain text) |
| `POST` | `/webhook` | Receives incoming messages, dispatches to `handle_message` via `BackgroundTasks` |
| `GET` | `/health` | Returns `{"status": "ok"}` |

**Meta webhook verification (GET /webhook):**
- Query params: `hub.mode`, `hub.verify_token`, `hub.challenge`
- If `hub.mode == "subscribe"` AND `hub.verify_token == META_VERIFY_TOKEN` → return `hub.challenge` as `PlainTextResponse`
- Otherwise → return HTTP 403

**Meta POST /webhook body structure:**
```json
{
  "object": "whatsapp_business_account",
  "entry": [{
    "changes": [{
      "value": {
        "messages": [{
          "from": "923001234567",
          "text": {"body": "Spent 1200 on groceries"},
          "type": "text"
        }]
      }
    }]
  }]
}
```

**Parsing rule:** Only process messages where `message["type"] == "text"`. Ignore status updates (no `"messages"` key in value).

**Lifespan:**
1. `init_db()` — create tables
2. `scheduler.add_job(send_daily_summaries, "cron", hour=16, minute=0)` (16:00 UTC = 21:00 PKT)
3. `scheduler.start()`
4. On shutdown: `scheduler.shutdown()`

**Always return HTTP 200 immediately** from POST /webhook (even if parsing fails), then handle in background.

---

## 7. Dependencies (`requirements.txt`)

```
fastapi==0.115.5
uvicorn[standard]==0.32.1
python-multipart==0.0.12
groq==0.12.0
httpx==0.27.2
sqlalchemy==2.0.36
apscheduler==3.10.4
python-dotenv==1.0.1
pytest==8.3.3
pytest-asyncio==0.24.0
```

**Python version:** 3.14+

**Install command:**
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 8. Meta WhatsApp API Setup (Step by Step)

1. Go to [developers.facebook.com](https://developers.facebook.com)
2. Create a new App → choose **Business** type
3. Add **WhatsApp** product to the app
4. Under WhatsApp → API Setup:
   - Copy **Phone Number ID** → `META_PHONE_NUMBER_ID`
   - Generate a **Permanent Token** → `META_ACCESS_TOKEN`
5. Under WhatsApp → Configuration → Webhook:
   - Callback URL: `https://your-server.com/webhook`
   - Verify Token: the value you put in `META_VERIFY_TOKEN`
   - Subscribe to: `messages`
6. For local dev, use [ngrok](https://ngrok.com): `ngrok http 8000`

---

## 9. Groq API Setup

1. Go to [console.groq.com](https://console.groq.com)
2. Create account → API Keys → Create Key
3. Copy key → `GROQ_API_KEY`
4. Free tier: 6,000 tokens/min on LLaMA 3.3-70b (plenty for a personal bot)

---

## 10. Running the Project

```bash
# Development
uvicorn app.main:app --reload --port 8000

# Production (Railway / Render)
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

---

## 11. Running Tests

```bash
# All tests
pytest tests/ -v

# Single module test
pytest tests/test_database.py -v
pytest tests/test_ai_processor.py -v

# With coverage
pip install pytest-cov
pytest tests/ --cov=app --cov-report=term-missing
```

---

## 12. Intent → Data Flow Summary

| User says | Intent | DB ops | Reply |
|---|---|---|---|
| "Spent 1200 on groceries" | add_expense | save_expense | Confirmation + category total |
| "monthly report" | monthly_report | get_monthly_expenses(this) + get_monthly_expenses(prev) | Full breakdown |
| "today" | today_summary | get_today_expenses | Today list |
| "week" | week_summary | get_week_expenses | Grouped by day |
| "How much on food?" | custom_query | get_monthly_expenses → text | Groq free-form answer |
| "undo" | undo | delete_last_expense | Deleted / nothing found |
| "set budget 20000" | set_budget | set_user_budget | Budget confirmed + % used |
| "help" | help | none | HELP_TEXT constant |
| anything else | unknown | none | Hint message |

---

## 13. Coding Conventions

- **Type hints everywhere** — all function parameters and return types annotated
- **`from __future__ import annotations`** at top of every file (Python 3.14 forward-ref safety)
- **Docstrings** on every public function (one-line minimum)
- **No bare `except`** — always catch specific exceptions
- **Logging** — use `logger = logging.getLogger(__name__)` in every module
- **No `print()`** in app code — only in tests
- **Constants in UPPER_SNAKE_CASE**, functions in `snake_case`, classes in `PascalCase`
- **DB session always closed in `finally` block** — no context managers to keep it explicit
- **Never raise from `send_whatsapp` or `parse_message`** — they log and return gracefully
