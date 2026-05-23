# Module Build Prompts + Test Files

> Build modules **in order 1 → 7**. Test each module before moving to the next.
> Every prompt is self-contained — paste it into an AI chat (or use it as your own spec) to generate that module.
> Test files are complete, copy-paste ready pytest code.

---

---

# MODULE 1 — `app/database.py`

## Build Prompt

```
Build the file app/database.py for a WhatsApp expense tracker.

Language: Python 3.14
ORM: SQLAlchemy 2.x (DeclarativeBase style)
Database: SQLite (file: expenses.db in the project root)

Requirements:

1. Add `from __future__ import annotations` at the top.

2. Use these env vars (loaded via python-dotenv):
   - DATABASE_URL → defaults to "sqlite:///./expenses.db"

3. SQLAlchemy engine setup:
   - For SQLite: connect_args={"check_same_thread": False}
   - For anything else: no connect_args
   - Use create_engine with the DATABASE_URL

4. Define these two ORM models using DeclarativeBase:

   class User:
     - id: Integer, PK, autoincrement
     - phone: String, unique, not null, indexed  (E.164 without +, e.g. "923001234567")
     - budget: Float, nullable  (monthly budget)
     - currency: String, default "Rs"
     - created: DateTime, default datetime.utcnow
     - relationship to Expense: one-to-many, cascade="all, delete"

   class Expense:
     - id: Integer, PK, autoincrement
     - user_id: Integer, FK to users.id, not null
     - amount: Float, not null
     - category: String, not null
     - description: String, nullable
     - expense_date: Date, default date.today
     - created: DateTime, default datetime.utcnow
     - relationship back to User

5. Define a module-level CATEGORIES constant:
   ["Groceries", "Food & Dining", "Transport", "Utilities", "Shopping",
    "Health", "Entertainment", "Education", "Rent", "Other"]

6. Define these helper functions (all take `db: Session` as first arg):

   init_db() → None
     Creates all tables via Base.metadata.create_all

   get_db() → Session
     Returns a new Session(engine)

   get_or_create_user(db, phone: str) → User
     Query for user by phone. If not found, create and commit. Return user.

   save_expense(db, user: User, amount: float, category: str,
                description: str, expense_date: date) → Expense
     Insert new Expense row, commit, refresh, return it.

   get_monthly_expenses(db, user: User, year: int, month: int) → list[Expense]
     Return all expenses for this user in the given year+month.
     Use SQLAlchemy func.strftime('%Y', Expense.expense_date) and
     func.strftime('%m', Expense.expense_date) for filtering (SQLite compatible).
     Order by expense_date descending.

   get_today_expenses(db, user: User) → list[Expense]
     Return expenses where expense_date == date.today()

   get_week_expenses(db, user: User) → list[Expense]
     Return expenses from Monday of the current week to today (inclusive).
     Compute start_of_week = date.today() - timedelta(days=date.today().weekday())

   delete_last_expense(db, user: User) → bool
     Find the most recently created expense (order by created desc).
     If found: delete, commit, return True. Else: return False.

   set_user_budget(db, user: User, amount: float) → None
     Set user.budget = amount, commit.

   get_all_users(db) → list[User]
     Return all User rows.

7. Add a logger: logger = logging.getLogger(__name__)
8. Every function must have a one-line docstring.
9. No business logic, no formatting, no API calls in this file.
```

---

## Test File — `tests/test_database.py`

```python
from __future__ import annotations

import os
import pytest
from datetime import date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Use an in-memory SQLite DB for tests — override before importing the module
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.database import (
    Base, User, Expense, CATEGORIES,
    init_db, get_db, get_or_create_user, save_expense,
    get_monthly_expenses, get_today_expenses, get_week_expenses,
    delete_last_expense, set_user_budget, get_all_users,
)


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture()
def db():
    """Fresh in-memory DB session for each test."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = Session(engine)
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture()
def user(db):
    """A pre-created user."""
    return get_or_create_user(db, "923001234567")


@pytest.fixture()
def expense(db, user):
    """A pre-saved expense."""
    return save_expense(db, user, 1200.0, "Groceries", "groceries", date.today())


# ─── CATEGORIES ──────────────────────────────────────────────────────────────

def test_categories_is_list_of_strings():
    assert isinstance(CATEGORIES, list)
    assert all(isinstance(c, str) for c in CATEGORIES)
    assert "Groceries" in CATEGORIES
    assert "Other" in CATEGORIES
    assert len(CATEGORIES) == 10


# ─── get_or_create_user ──────────────────────────────────────────────────────

def test_create_user_new(db):
    user = get_or_create_user(db, "923001234567")
    assert user.id is not None
    assert user.phone == "923001234567"
    assert user.currency == "Rs"
    assert user.budget is None


def test_get_existing_user(db):
    u1 = get_or_create_user(db, "923001234567")
    u2 = get_or_create_user(db, "923001234567")
    assert u1.id == u2.id  # same row, not duplicated


def test_two_different_users(db):
    u1 = get_or_create_user(db, "923001111111")
    u2 = get_or_create_user(db, "923002222222")
    assert u1.id != u2.id


# ─── save_expense ─────────────────────────────────────────────────────────────

def test_save_expense_returns_expense(db, user):
    e = save_expense(db, user, 500.0, "Food & Dining", "lunch", date.today())
    assert e.id is not None
    assert e.amount == 500.0
    assert e.category == "Food & Dining"
    assert e.description == "lunch"
    assert e.user_id == user.id


def test_save_expense_persists(db, user):
    save_expense(db, user, 800.0, "Transport", "petrol", date.today())
    expenses = db.query(Expense).filter(Expense.user_id == user.id).all()
    assert len(expenses) == 1
    assert expenses[0].amount == 800.0


def test_save_expense_with_past_date(db, user):
    yesterday = date.today() - timedelta(days=1)
    e = save_expense(db, user, 300.0, "Groceries", "sabzi", yesterday)
    assert e.expense_date == yesterday


# ─── get_monthly_expenses ────────────────────────────────────────────────────

def test_get_monthly_expenses_current_month(db, user):
    today = date.today()
    save_expense(db, user, 100.0, "Groceries", "test", today)
    save_expense(db, user, 200.0, "Transport", "test", today)
    result = get_monthly_expenses(db, user, today.year, today.month)
    assert len(result) == 2


def test_get_monthly_expenses_excludes_other_months(db, user):
    today = date.today()
    old = date(2020, 1, 15)
    save_expense(db, user, 100.0, "Groceries", "old", old)
    save_expense(db, user, 200.0, "Transport", "now", today)
    result = get_monthly_expenses(db, user, today.year, today.month)
    assert len(result) == 1
    assert result[0].description == "now"


def test_get_monthly_expenses_empty(db, user):
    result = get_monthly_expenses(db, user, 2020, 1)
    assert result == []


def test_get_monthly_expenses_ordered_desc(db, user):
    today = date.today()
    yesterday = today - timedelta(days=1)
    save_expense(db, user, 100.0, "Groceries", "first", yesterday)
    save_expense(db, user, 200.0, "Transport", "second", today)
    result = get_monthly_expenses(db, user, today.year, today.month)
    # Most recent first
    assert result[0].expense_date >= result[-1].expense_date


# ─── get_today_expenses ──────────────────────────────────────────────────────

def test_get_today_expenses(db, user):
    today = date.today()
    yesterday = today - timedelta(days=1)
    save_expense(db, user, 100.0, "Groceries", "today", today)
    save_expense(db, user, 200.0, "Transport", "yesterday", yesterday)
    result = get_today_expenses(db, user)
    assert len(result) == 1
    assert result[0].description == "today"


def test_get_today_expenses_empty(db, user):
    result = get_today_expenses(db, user)
    assert result == []


# ─── get_week_expenses ───────────────────────────────────────────────────────

def test_get_week_expenses_includes_today(db, user):
    save_expense(db, user, 500.0, "Groceries", "today", date.today())
    result = get_week_expenses(db, user)
    assert len(result) >= 1


def test_get_week_expenses_excludes_last_week(db, user):
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday())
    last_week = start_of_week - timedelta(days=1)
    save_expense(db, user, 100.0, "Groceries", "last week", last_week)
    save_expense(db, user, 200.0, "Transport", "this week", today)
    result = get_week_expenses(db, user)
    descriptions = [e.description for e in result]
    assert "this week" in descriptions
    assert "last week" not in descriptions


# ─── delete_last_expense ─────────────────────────────────────────────────────

def test_delete_last_expense_true(db, user):
    save_expense(db, user, 100.0, "Groceries", "first", date.today())
    save_expense(db, user, 200.0, "Transport", "second", date.today())
    result = delete_last_expense(db, user)
    assert result is True
    remaining = db.query(Expense).filter(Expense.user_id == user.id).all()
    assert len(remaining) == 1


def test_delete_last_expense_false_when_empty(db, user):
    result = delete_last_expense(db, user)
    assert result is False


def test_delete_last_expense_removes_most_recent(db, user):
    e1 = save_expense(db, user, 100.0, "Groceries", "older", date.today())
    e2 = save_expense(db, user, 200.0, "Transport", "newer", date.today())
    delete_last_expense(db, user)
    remaining = db.query(Expense).filter(Expense.user_id == user.id).all()
    assert len(remaining) == 1
    assert remaining[0].id == e1.id  # newer (e2) was deleted


# ─── set_user_budget ─────────────────────────────────────────────────────────

def test_set_user_budget(db, user):
    set_user_budget(db, user, 20000.0)
    db.refresh(user)
    assert user.budget == 20000.0


def test_set_user_budget_update(db, user):
    set_user_budget(db, user, 10000.0)
    set_user_budget(db, user, 25000.0)
    db.refresh(user)
    assert user.budget == 25000.0


# ─── get_all_users ───────────────────────────────────────────────────────────

def test_get_all_users(db):
    get_or_create_user(db, "923001111111")
    get_or_create_user(db, "923002222222")
    get_or_create_user(db, "923003333333")
    users = get_all_users(db)
    assert len(users) == 3


def test_get_all_users_empty(db):
    users = get_all_users(db)
    assert users == []
```

---

---

# MODULE 2 — `app/ai_processor.py`

## Build Prompt

```
Build the file app/ai_processor.py for a WhatsApp expense tracker.

Language: Python 3.14
AI SDK: groq (official Python package, pip install groq)
Model: llama-3.3-70b-versatile
Temperature: 0.1
Max tokens: 400

Requirements:

1. Add `from __future__ import annotations` at top.

2. Load GROQ_API_KEY from environment (python-dotenv). Initialise:
   client = Groq(api_key=os.environ["GROQ_API_KEY"])

3. Define these intent constants:
   INTENT_EXPENSE  = "add_expense"
   INTENT_REPORT   = "monthly_report"
   INTENT_TODAY    = "today_summary"
   INTENT_WEEK     = "week_summary"
   INTENT_QUERY    = "custom_query"
   INTENT_UNDO     = "undo"
   INTENT_BUDGET   = "set_budget"
   INTENT_HELP     = "help"
   INTENT_UNKNOWN  = "unknown"

4. Define CATEGORIES list (same as database.py — do NOT import from database.py to avoid circular imports):
   ["Groceries", "Food & Dining", "Transport", "Utilities", "Shopping",
    "Health", "Entertainment", "Education", "Rent", "Other"]

5. Define the SYSTEM_PROMPT string (see exact prompt below).

6. Implement parse_message(message: str) -> dict:
   - Replace {TODAY} in the system prompt with date.today().isoformat()
   - Call Groq chat completions API with system + user message
   - Strip the response, parse as JSON
   - On json.JSONDecodeError or any exception: log the error, return {"intent": "unknown"}
   - Never raise

7. Implement answer_custom_query(query: str, expenses_text: str) -> str:
   - System prompt: "You are a personal finance assistant. Answer the user's question
     based on their expense data. Be concise, use Rs for currency, no markdown headers,
     plain WhatsApp-friendly text with emojis only."
   - User message: f"My expenses this month:\n{expenses_text}\n\nQuestion: {query}"
   - Return the response text string
   - On any exception: log, return "Sorry, couldn't process that right now."

--- SYSTEM PROMPT (use exactly) ---

You are an AI that parses WhatsApp expense messages. Return ONLY valid JSON. No markdown fences, no explanation, no extra text.

Today is {TODAY}.

Possible intents and their JSON shapes:

1. add_expense — user is logging a purchase
{"intent":"add_expense","amount":<float>,"category":"<category>","description":"<1-4 words>","date":"<YYYY-MM-DD>","confidence":<0.0-1.0>}

2. set_budget — user sets a monthly spending limit
{"intent":"set_budget","amount":<float>}

3. monthly_report — user wants their monthly summary (keywords: report, monthly, this month, mahina)
{"intent":"monthly_report"}

4. today_summary — user wants today's spending (keywords: today, aaj, daily)
{"intent":"today_summary"}

5. week_summary — user wants this week's spending (keywords: week, hafta)
{"intent":"week_summary"}

6. custom_query — user asks a specific question about their spending
{"intent":"custom_query","query":"<cleaned question>"}

7. undo — user wants to delete the last entry (keywords: undo, delete last, galat, cancel)
{"intent":"undo"}

8. help — user asks what commands are available
{"intent":"help"}

9. unknown — none of the above
{"intent":"unknown"}

CATEGORY RULES (pick exactly one from the list):
- Groceries: grocery, groceries, sabzi, atta, flour, doodh, milk, vegetables, fruits
- Food & Dining: lunch, dinner, breakfast, chai, tea, food, pizza, burger, restaurant, cafe, khana
- Transport: petrol, fuel, uber, careem, bus, rickshaw, taxi, metro, car
- Utilities: electricity, bijli, gas, internet, wifi, water bill, bill
- Shopping: clothes, shoes, kapray, amazon, daraz, mall, market
- Health: doctor, medicine, dawa, clinic, hospital, pharmacy, lab test
- Entertainment: movie, cinema, netflix, spotify, game, ticket
- Education: fee, school, university, book, course, tuition
- Rent: rent, kiraya, house, apartment, flat
- Other: anything that doesn't clearly fit above

AMOUNT RULES:
- "1200", "1,200", "Rs 1200" → 1200.0
- "1.2k", "1.2K" → 1200.0
- "500 rupees" → 500.0
- If no amount found → 0.0

DATE RULES:
- "yesterday", "kal" → today minus 1 day
- "last Monday" → compute the last Monday date
- No date mentioned → today ({TODAY})
- Always output as YYYY-MM-DD

CONFIDENCE: 1.0 if amount and category are very clear, lower if ambiguous.
```

---

## Test File — `tests/test_ai_processor.py`

```python
from __future__ import annotations

import json
import os
import pytest
from unittest.mock import patch, MagicMock

os.environ["GROQ_API_KEY"] = "test-key-not-real"

from app.ai_processor import (
    parse_message, answer_custom_query,
    INTENT_EXPENSE, INTENT_REPORT, INTENT_TODAY, INTENT_WEEK,
    INTENT_QUERY, INTENT_UNDO, INTENT_BUDGET, INTENT_HELP, INTENT_UNKNOWN,
    CATEGORIES,
)


# ─── Helper to mock Groq response ────────────────────────────────────────────

def mock_groq_response(json_dict: dict):
    """Returns a mock that makes client.chat.completions.create return json_dict as text."""
    mock_msg = MagicMock()
    mock_msg.content = json.dumps(json_dict)
    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]
    return mock_completion


# ─── INTENT CONSTANTS ────────────────────────────────────────────────────────

def test_intent_constants_are_strings():
    assert INTENT_EXPENSE == "add_expense"
    assert INTENT_REPORT  == "monthly_report"
    assert INTENT_TODAY   == "today_summary"
    assert INTENT_WEEK    == "week_summary"
    assert INTENT_QUERY   == "custom_query"
    assert INTENT_UNDO    == "undo"
    assert INTENT_BUDGET  == "set_budget"
    assert INTENT_HELP    == "help"
    assert INTENT_UNKNOWN == "unknown"


def test_categories_defined():
    assert isinstance(CATEGORIES, list)
    assert len(CATEGORIES) == 10
    assert "Groceries" in CATEGORIES


# ─── parse_message — happy paths ─────────────────────────────────────────────

def test_parse_expense_basic():
    payload = {
        "intent": "add_expense",
        "amount": 1200.0,
        "category": "Groceries",
        "description": "groceries",
        "date": "2025-05-13",
        "confidence": 0.99,
    }
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("Spent 1200 on groceries")

    assert result["intent"] == INTENT_EXPENSE
    assert result["amount"] == 1200.0
    assert result["category"] == "Groceries"
    assert "date" in result
    assert result["confidence"] > 0


def test_parse_expense_amount_as_float():
    payload = {"intent": "add_expense", "amount": 800.0, "category": "Transport",
               "description": "petrol", "date": "2025-05-13", "confidence": 0.95}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("Petrol 800")
    assert isinstance(result["amount"], float)


def test_parse_monthly_report():
    payload = {"intent": "monthly_report"}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("monthly report")
    assert result["intent"] == INTENT_REPORT


def test_parse_today():
    payload = {"intent": "today_summary"}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("today")
    assert result["intent"] == INTENT_TODAY


def test_parse_week():
    payload = {"intent": "week_summary"}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("this week")
    assert result["intent"] == INTENT_WEEK


def test_parse_undo():
    payload = {"intent": "undo"}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("undo")
    assert result["intent"] == INTENT_UNDO


def test_parse_budget():
    payload = {"intent": "set_budget", "amount": 20000.0}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("set budget 20000")
    assert result["intent"] == INTENT_BUDGET
    assert result["amount"] == 20000.0


def test_parse_help():
    payload = {"intent": "help"}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("help")
    assert result["intent"] == INTENT_HELP


def test_parse_custom_query():
    payload = {"intent": "custom_query", "query": "how much on food this week?"}
    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_groq_response(payload)):
        result = parse_message("How much did I spend on food this week?")
    assert result["intent"] == INTENT_QUERY
    assert "query" in result


# ─── parse_message — error handling ──────────────────────────────────────────

def test_parse_message_bad_json_returns_unknown():
    mock_msg = MagicMock()
    mock_msg.content = "this is not json at all!!"
    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_completion):
        result = parse_message("some message")
    assert result["intent"] == INTENT_UNKNOWN


def test_parse_message_api_exception_returns_unknown():
    with patch("app.ai_processor.client.chat.completions.create",
               side_effect=Exception("API down")):
        result = parse_message("Spent 500 on lunch")
    assert result["intent"] == INTENT_UNKNOWN


def test_parse_message_never_raises():
    """parse_message must never raise, no matter what."""
    with patch("app.ai_processor.client.chat.completions.create",
               side_effect=RuntimeError("unexpected")):
        try:
            result = parse_message("random text")
            assert result["intent"] == INTENT_UNKNOWN
        except Exception:
            pytest.fail("parse_message raised an exception — it must not")


# ─── answer_custom_query ─────────────────────────────────────────────────────

def test_answer_custom_query_returns_string():
    mock_msg = MagicMock()
    mock_msg.content = "You spent Rs 3,200 on food this month."
    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch("app.ai_processor.client.chat.completions.create",
               return_value=mock_completion):
        result = answer_custom_query(
            "How much on food?",
            "2025-05-13 | Food & Dining | Rs 350 | lunch\n2025-05-12 | Food & Dining | Rs 450 | dinner"
        )
    assert isinstance(result, str)
    assert len(result) > 0


def test_answer_custom_query_exception_returns_fallback():
    with patch("app.ai_processor.client.chat.completions.create",
               side_effect=Exception("network error")):
        result = answer_custom_query("some question", "some data")
    assert isinstance(result, str)
    assert "sorry" in result.lower() or "couldn't" in result.lower()
```

---

---

# MODULE 3 — `app/whatsapp.py`

## Build Prompt

```
Build the file app/whatsapp.py for a WhatsApp expense tracker.

Language: Python 3.14
HTTP client: httpx (sync)
API: Meta WhatsApp Cloud API

Requirements:

1. Add `from __future__ import annotations` at top.

2. Load these env vars:
   - META_ACCESS_TOKEN  (required)
   - META_PHONE_NUMBER_ID (required)

3. Define the API URL as a constant:
   META_API_URL = f"https://graph.facebook.com/v18.0/{META_PHONE_NUMBER_ID}/messages"

4. Implement send_whatsapp(to_phone: str, message: str) -> None:
   - to_phone is E.164 format WITHOUT the '+' (e.g. "923001234567")
   - Truncate message to 4096 characters max (Meta limit)
   - Build headers:
       {"Authorization": f"Bearer {META_ACCESS_TOKEN}", "Content-Type": "application/json"}
   - Build payload:
       {
         "messaging_product": "whatsapp",
         "recipient_type": "individual",
         "to": to_phone,
         "type": "text",
         "text": {"body": message, "preview_url": False}
       }
   - POST to META_API_URL with httpx.post(url, headers=headers, json=payload, timeout=10.0)
   - On success (2xx): log "Sent to {to_phone}, status {status_code}"
   - On httpx.HTTPStatusError: log the status code and response body. Do NOT raise.
   - On httpx.RequestError (timeout, connection error): log the error. Do NOT raise.
   - On any other Exception: log it. Do NOT raise.
   - Function must NEVER raise under any circumstance.

5. Add logger = logging.getLogger(__name__)
6. One-line docstring on the function.
```

---

## Test File — `tests/test_whatsapp.py`

```python
from __future__ import annotations

import os
import pytest
import httpx
from unittest.mock import patch, MagicMock

os.environ["META_ACCESS_TOKEN"]    = "test-token"
os.environ["META_PHONE_NUMBER_ID"] = "1234567890"

from app.whatsapp import send_whatsapp


# ─── Helpers ─────────────────────────────────────────────────────────────────

def make_response(status_code: int, json_body: dict | None = None) -> MagicMock:
    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = status_code
    mock_resp.json.return_value = json_body or {}
    mock_resp.text = str(json_body)
    if status_code >= 400:
        mock_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            message=f"HTTP {status_code}",
            request=MagicMock(),
            response=mock_resp,
        )
    else:
        mock_resp.raise_for_status.return_value = None
    return mock_resp


# ─── Happy path ──────────────────────────────────────────────────────────────

def test_send_whatsapp_success():
    """Should not raise on 200."""
    with patch("httpx.post", return_value=make_response(200, {"messages": [{"id": "wam_id"}]})) as mock_post:
        send_whatsapp("923001234567", "Hello!")
    mock_post.assert_called_once()


def test_send_whatsapp_correct_payload():
    """Payload must match Meta API spec."""
    with patch("httpx.post", return_value=make_response(200)) as mock_post:
        send_whatsapp("923001234567", "Test message")

    call_kwargs = mock_post.call_args.kwargs
    payload = call_kwargs["json"]

    assert payload["messaging_product"] == "whatsapp"
    assert payload["recipient_type"] == "individual"
    assert payload["to"] == "923001234567"
    assert payload["type"] == "text"
    assert payload["text"]["body"] == "Test message"


def test_send_whatsapp_correct_headers():
    """Must include Bearer auth header."""
    with patch("httpx.post", return_value=make_response(200)) as mock_post:
        send_whatsapp("923001234567", "Test")

    headers = mock_post.call_args.kwargs["headers"]
    assert "Authorization" in headers
    assert headers["Authorization"].startswith("Bearer ")
    assert headers["Content-Type"] == "application/json"


def test_send_whatsapp_truncates_long_message():
    """Messages over 4096 chars must be truncated."""
    long_msg = "A" * 5000

    with patch("httpx.post", return_value=make_response(200)) as mock_post:
        send_whatsapp("923001234567", long_msg)

    payload = mock_post.call_args.kwargs["json"]
    assert len(payload["text"]["body"]) <= 4096


# ─── Error handling — must never raise ───────────────────────────────────────

def test_send_whatsapp_http_error_does_not_raise():
    """HTTP 4xx/5xx must be caught silently."""
    with patch("httpx.post", return_value=make_response(400, {"error": {"message": "bad request"}})):
        try:
            send_whatsapp("923001234567", "Hello")
        except Exception:
            pytest.fail("send_whatsapp raised on HTTP error — it must not")


def test_send_whatsapp_401_does_not_raise():
    with patch("httpx.post", return_value=make_response(401)):
        try:
            send_whatsapp("923001234567", "Hello")
        except Exception:
            pytest.fail("send_whatsapp raised on 401")


def test_send_whatsapp_timeout_does_not_raise():
    with patch("httpx.post", side_effect=httpx.TimeoutException("timed out")):
        try:
            send_whatsapp("923001234567", "Hello")
        except Exception:
            pytest.fail("send_whatsapp raised on timeout")


def test_send_whatsapp_connection_error_does_not_raise():
    with patch("httpx.post", side_effect=httpx.ConnectError("refused")):
        try:
            send_whatsapp("923001234567", "Hello")
        except Exception:
            pytest.fail("send_whatsapp raised on connection error")


def test_send_whatsapp_unexpected_exception_does_not_raise():
    with patch("httpx.post", side_effect=RuntimeError("something unexpected")):
        try:
            send_whatsapp("923001234567", "Hello")
        except Exception:
            pytest.fail("send_whatsapp raised on unexpected error")


def test_send_whatsapp_returns_none():
    with patch("httpx.post", return_value=make_response(200)):
        result = send_whatsapp("923001234567", "Hi")
    assert result is None
```

---

---

# MODULE 4 — `app/reports.py`

## Build Prompt

```
Build the file app/reports.py for a WhatsApp expense tracker.

Language: Python 3.14
Dependencies: only stdlib + app.database (for type hints only)

Requirements:

1. Add `from __future__ import annotations` at top.
2. Only import from: stdlib, and `from app.database import Expense` (type hints only).
3. No I/O, no API calls, no DB queries — pure functions that format text.

4. Define CATEGORY_EMOJI dict:
   {"Groceries": "🛒", "Food & Dining": "🍽", "Transport": "⛽",
    "Utilities": "💡", "Shopping": "🛍", "Health": "💊",
    "Entertainment": "🎬", "Education": "📚", "Rent": "🏠", "Other": "📦"}

5. Define HELP_TEXT as a module-level string constant — a WhatsApp-formatted
   help message listing all commands with examples. Use *bold* for headers
   (WhatsApp markdown). Include: adding expenses, reports (monthly/today/week),
   set budget, undo, help, and a tip about asking custom questions.
   Section separator: ━━━━━━━━━━━━━━

6. Implement format_expense_confirmation(
       amount: float, category: str, description: str,
       expense_date: date, monthly_total: float,
       budget: float | None, currency: str = "Rs"
   ) -> str:
   - First line: "✅ *Saved!*"
   - If description: "📝 {description}"
   - "{emoji} Category: {category}"
   - "💰 Amount: {currency} {amount:,.0f}"
   - "📅 Date: today" (if expense_date == date.today()) else "📅 Date: {DD Mon}"
   - Blank line
   - "This month in {category}: {currency} {monthly_total:,.0f}"
   - If budget is set and monthly_total/budget >= 1.0: append "🚨 Monthly budget exceeded!"
   - If budget is set and monthly_total/budget >= 0.8: append "⚠️ {pct:.0f}% of monthly budget used"

7. Implement format_monthly_report(
       expenses: list[Expense], year: int, month: int,
       budget: float | None, currency: str = "Rs",
       prev_total: float | None = None
   ) -> str:
   - Empty list → return "📭 No expenses recorded for {Month YYYY}."
   - Header: "📊 *{Month YYYY} Report*"
   - Separator line
   - Group expenses by category, sorted descending by total amount
   - Each line: "{emoji} {category} — {currency} {total:,.0f} ({pct:.0f}%)"
   - Separator line
   - "💸 Total: {currency} {grand_total:,.0f}"
   - If prev_total > 0: "📈 vs last month: {delta:+.0f}%" (📈 if positive, 📉 if negative)
   - If budget: show budget status (same thresholds as confirmation: 80%=⚠️, 100%=🚨)
   - Last line: "🔢 {count} transactions"

8. Implement format_today_summary(expenses: list[Expense], currency: str = "Rs") -> str:
   - Empty → "📭 No expenses today. Great saving!"
   - Header: "📅 *Today's Expenses*"
   - Separator
   - Each expense: "{emoji} {description or category} — {currency} {amount:,.0f}"
   - Separator
   - "💸 Total: {currency} {total:,.0f}"

9. Implement format_week_summary(expenses: list[Expense], currency: str = "Rs") -> str:
   - Empty → "📭 No expenses this week."
   - Header: "📅 *This Week*"
   - Separator
   - Group by date, sorted ascending. Each day: "  {Mon DD}: {currency} {day_total:,.0f}"
   - Separator
   - "💸 Total: {currency} {grand_total:,.0f}"

10. All amounts formatted with thousands separator: {amount:,.0f}
11. All functions must handle empty lists gracefully — never crash.
12. One-line docstring on each function.
```

---

## Test File — `tests/test_reports.py`

```python
from __future__ import annotations

import pytest
from datetime import date, timedelta

from app.reports import (
    CATEGORY_EMOJI, HELP_TEXT,
    format_expense_confirmation,
    format_monthly_report,
    format_today_summary,
    format_week_summary,
)
from app.database import Expense


# ─── Helpers ─────────────────────────────────────────────────────────────────

def make_expense(amount: float, category: str, description: str = "test",
                 expense_date: date | None = None) -> Expense:
    """Build a dummy Expense object (not persisted) for testing formatters."""
    e = Expense()
    e.amount = amount
    e.category = category
    e.description = description
    e.expense_date = expense_date or date.today()
    return e


# ─── CATEGORY_EMOJI ──────────────────────────────────────────────────────────

def test_category_emoji_has_all_categories():
    from app.database import CATEGORIES
    for cat in CATEGORIES:
        assert cat in CATEGORY_EMOJI, f"Missing emoji for {cat}"


def test_category_emoji_values_are_strings():
    for emoji in CATEGORY_EMOJI.values():
        assert isinstance(emoji, str)


# ─── HELP_TEXT ────────────────────────────────────────────────────────────────

def test_help_text_is_string():
    assert isinstance(HELP_TEXT, str)
    assert len(HELP_TEXT) > 100


def test_help_text_contains_key_commands():
    lower = HELP_TEXT.lower()
    assert "report" in lower
    assert "budget" in lower
    assert "undo" in lower
    assert "today" in lower


# ─── format_expense_confirmation ─────────────────────────────────────────────

def test_confirmation_basic():
    result = format_expense_confirmation(
        amount=1200.0, category="Groceries", description="groceries",
        expense_date=date.today(), monthly_total=4800.0, budget=None
    )
    assert "✅" in result
    assert "Groceries" in result
    assert "1,200" in result
    assert "today" in result.lower()


def test_confirmation_shows_description():
    result = format_expense_confirmation(
        1200.0, "Groceries", "sabzi mandi", date.today(), 1200.0, None
    )
    assert "sabzi mandi" in result


def test_confirmation_past_date_shows_formatted():
    yesterday = date.today() - timedelta(days=1)
    result = format_expense_confirmation(
        500.0, "Transport", "petrol", yesterday, 1000.0, None
    )
    assert "today" not in result.lower()
    # Should show a formatted date instead
    assert str(yesterday.day) in result or yesterday.strftime("%b") in result


def test_confirmation_budget_exceeded():
    result = format_expense_confirmation(
        5000.0, "Groceries", "test", date.today(),
        monthly_total=11000.0, budget=10000.0
    )
    assert "🚨" in result or "exceeded" in result.lower()


def test_confirmation_budget_warning_80():
    result = format_expense_confirmation(
        500.0, "Groceries", "test", date.today(),
        monthly_total=8500.0, budget=10000.0
    )
    assert "⚠️" in result or "%" in result


def test_confirmation_no_budget_no_warning():
    result = format_expense_confirmation(
        500.0, "Groceries", "test", date.today(),
        monthly_total=500.0, budget=None
    )
    assert "🚨" not in result
    assert "budget" not in result.lower()


def test_confirmation_monthly_total_shown():
    result = format_expense_confirmation(
        300.0, "Transport", "bus", date.today(),
        monthly_total=2100.0, budget=None
    )
    assert "2,100" in result


# ─── format_monthly_report ───────────────────────────────────────────────────

def test_monthly_report_empty():
    result = format_monthly_report([], 2025, 5, None)
    assert "📭" in result
    assert "May 2025" in result


def test_monthly_report_has_total():
    expenses = [
        make_expense(1200.0, "Groceries"),
        make_expense(800.0, "Transport"),
        make_expense(500.0, "Food & Dining"),
    ]
    result = format_monthly_report(expenses, 2025, 5, None)
    assert "2,500" in result  # total


def test_monthly_report_categories_present():
    expenses = [
        make_expense(1200.0, "Groceries"),
        make_expense(800.0, "Transport"),
    ]
    result = format_monthly_report(expenses, 2025, 5, None)
    assert "Groceries" in result
    assert "Transport" in result


def test_monthly_report_sorted_by_amount_desc():
    expenses = [
        make_expense(200.0, "Transport"),
        make_expense(1200.0, "Groceries"),
        make_expense(500.0, "Food & Dining"),
    ]
    result = format_monthly_report(expenses, 2025, 5, None)
    groceries_pos = result.index("Groceries")
    transport_pos = result.index("Transport")
    assert groceries_pos < transport_pos  # highest first


def test_monthly_report_percentage():
    expenses = [make_expense(1000.0, "Groceries"), make_expense(1000.0, "Transport")]
    result = format_monthly_report(expenses, 2025, 5, None)
    assert "50%" in result


def test_monthly_report_vs_last_month_increase():
    expenses = [make_expense(12000.0, "Groceries")]
    result = format_monthly_report(expenses, 2025, 5, None, prev_total=10000.0)
    assert "📈" in result
    assert "+20%" in result


def test_monthly_report_vs_last_month_decrease():
    expenses = [make_expense(8000.0, "Groceries")]
    result = format_monthly_report(expenses, 2025, 5, None, prev_total=10000.0)
    assert "📉" in result


def test_monthly_report_transaction_count():
    expenses = [make_expense(100.0, "Groceries") for _ in range(5)]
    result = format_monthly_report(expenses, 2025, 5, None)
    assert "5" in result


def test_monthly_report_budget_exceeded():
    expenses = [make_expense(12000.0, "Groceries")]
    result = format_monthly_report(expenses, 2025, 5, budget=10000.0)
    assert "🚨" in result


# ─── format_today_summary ────────────────────────────────────────────────────

def test_today_summary_empty():
    result = format_today_summary([])
    assert "📭" in result


def test_today_summary_shows_expenses():
    expenses = [
        make_expense(500.0, "Food & Dining", "lunch"),
        make_expense(800.0, "Transport", "petrol"),
    ]
    result = format_today_summary(expenses)
    assert "lunch" in result or "Food" in result
    assert "petrol" in result or "Transport" in result


def test_today_summary_total():
    expenses = [make_expense(500.0, "Food & Dining"), make_expense(800.0, "Transport")]
    result = format_today_summary(expenses)
    assert "1,300" in result


def test_today_summary_uses_description_if_available():
    expenses = [make_expense(500.0, "Food & Dining", "biryani")]
    result = format_today_summary(expenses)
    assert "biryani" in result


# ─── format_week_summary ─────────────────────────────────────────────────────

def test_week_summary_empty():
    result = format_week_summary([])
    assert "📭" in result


def test_week_summary_total():
    expenses = [
        make_expense(300.0, "Groceries", "test", date.today()),
        make_expense(200.0, "Transport", "test", date.today() - timedelta(days=1)),
    ]
    result = format_week_summary(expenses)
    assert "500" in result


def test_week_summary_groups_by_day():
    today = date.today()
    yesterday = today - timedelta(days=1)
    expenses = [
        make_expense(300.0, "Groceries", "test", today),
        make_expense(200.0, "Transport", "test", yesterday),
    ]
    result = format_week_summary(expenses)
    # Both days should appear
    assert today.strftime("%a") in result or str(today.day) in result
    assert yesterday.strftime("%a") in result or str(yesterday.day) in result
```

---

---

# MODULE 5 — `app/handler.py`

## Build Prompt

```
Build the file app/handler.py for a WhatsApp expense tracker.

Language: Python 3.14
Imports: app.database, app.ai_processor, app.reports, app.whatsapp

Requirements:

1. Add `from __future__ import annotations` at top.

2. Single public function:
   async def handle_message(phone: str, message: str) -> None

3. Inside handle_message, always wrap everything in try/except/finally:
   - try: all routing logic
   - except Exception: log the full traceback, send_whatsapp(phone, "⚠️ Something went wrong. Try again.")
   - finally: db.close()

4. Routing logic (step by step):

   a. parsed = parse_message(message)
   b. intent = parsed.get("intent", INTENT_UNKNOWN)
   c. db = get_db()
   d. user = get_or_create_user(db, phone)

   e. INTENT_EXPENSE:
      - amount = float(parsed.get("amount", 0))
      - If amount <= 0: send "⚠️ I couldn't detect an amount. Try: *Spent 500 on groceries*"  → return
      - category = parsed.get("category", "Other")
      - description = parsed.get("description", "")
      - date_str = parsed.get("date", date.today().isoformat())
      - Parse date_str with date.fromisoformat() — if ValueError: use date.today()
      - save_expense(db, user, amount, category, description, expense_date)
      - Get this month's expenses, compute category total
      - reply = format_expense_confirmation(amount, category, description, expense_date, cat_total, user.budget, user.currency)
      - send_whatsapp(phone, reply)

   f. INTENT_REPORT:
      - now = datetime.now()
      - expenses = get_monthly_expenses(db, user, now.year, now.month)
      - Compute prev month (handle January edge case)
      - prev_expenses = get_monthly_expenses(db, user, prev_year, prev_month)
      - prev_total = sum(e.amount for e in prev_expenses) or None
      - reply = format_monthly_report(expenses, now.year, now.month, user.budget, user.currency, prev_total)
      - send_whatsapp(phone, reply)

   g. INTENT_TODAY:
      - expenses = get_today_expenses(db, user)
      - reply = format_today_summary(expenses, user.currency)
      - send_whatsapp(phone, reply)

   h. INTENT_WEEK:
      - expenses = get_week_expenses(db, user)
      - reply = format_week_summary(expenses, user.currency)
      - send_whatsapp(phone, reply)

   i. INTENT_QUERY:
      - now = datetime.now()
      - expenses = get_monthly_expenses(db, user, now.year, now.month)
      - If empty: send "📭 No expenses this month to answer that."  → return
      - Build expenses_text: one line per expense: f"{e.expense_date} | {e.category} | {user.currency} {e.amount:,.0f} | {e.description}"
      - query = parsed.get("query", message)
      - reply = answer_custom_query(query, expenses_text)
      - send_whatsapp(phone, reply)

   j. INTENT_UNDO:
      - deleted = delete_last_expense(db, user)
      - send "↩️ Last expense deleted!" if True else "❌ No expenses found to delete."

   k. INTENT_BUDGET:
      - amount = float(parsed.get("amount", 0))
      - If amount <= 0: send "⚠️ Invalid budget. Try: *set budget 20000*"  → return
      - set_user_budget(db, user, amount)
      - Compute total_so_far for current month
      - pct = total_so_far / amount * 100
      - Build reply with confirmation + % used + warning if needed
      - send_whatsapp(phone, reply)

   l. INTENT_HELP:
      - send_whatsapp(phone, HELP_TEXT)

   m. INTENT_UNKNOWN (default):
      - send "🤔 I didn't understand that.\nTry: *Spent 500 on groceries* or type *help*"

5. logger = logging.getLogger(__name__) — use it throughout.
6. Docstring on handle_message.
```

---

## Test File — `tests/test_handler.py`

```python
from __future__ import annotations

import os
import pytest
import pytest_asyncio
from datetime import date
from unittest.mock import patch, MagicMock, AsyncMock

os.environ.setdefault("GROQ_API_KEY", "test")
os.environ.setdefault("META_ACCESS_TOKEN", "test")
os.environ.setdefault("META_PHONE_NUMBER_ID", "000")
os.environ.setdefault("META_VERIFY_TOKEN", "test")
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base, User, Expense

# Patch send_whatsapp globally before importing handler
with patch("app.whatsapp.send_whatsapp"):
    from app.handler import handle_message

PHONE = "923001234567"


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    """Each test gets a fresh in-memory DB injected via monkeypatch."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = Session(engine)

    monkeypatch.setattr("app.handler.get_db", lambda: session)
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def make_parse_result(intent: str, **kwargs):
    return {"intent": intent, **kwargs}


# ─── add_expense ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_expense_saves_to_db(fresh_db):
    parsed = make_parse_result("add_expense", amount=1200.0, category="Groceries",
                               description="groceries", date=date.today().isoformat(), confidence=0.99)
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "Spent 1200 on groceries")

    expenses = fresh_db.query(Expense).all()
    assert len(expenses) == 1
    assert expenses[0].amount == 1200.0
    assert expenses[0].category == "Groceries"


@pytest.mark.asyncio
async def test_handle_expense_sends_confirmation(fresh_db):
    parsed = make_parse_result("add_expense", amount=800.0, category="Transport",
                               description="petrol", date=date.today().isoformat(), confidence=0.95)
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "Petrol 800")

    mock_send.assert_called_once()
    reply = mock_send.call_args[0][1]
    assert "✅" in reply
    assert "Transport" in reply or "800" in reply


@pytest.mark.asyncio
async def test_handle_expense_zero_amount_sends_warning(fresh_db):
    parsed = make_parse_result("add_expense", amount=0.0, category="Other",
                               description="", date=date.today().isoformat(), confidence=0.3)
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "bought something")

    reply = mock_send.call_args[0][1]
    assert "⚠️" in reply
    expenses = fresh_db.query(Expense).all()
    assert len(expenses) == 0  # nothing saved


# ─── monthly_report ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_monthly_report_sends_message(fresh_db):
    parsed = make_parse_result("monthly_report")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "monthly report")
    mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_handle_monthly_report_empty(fresh_db):
    parsed = make_parse_result("monthly_report")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "monthly report")
    reply = mock_send.call_args[0][1]
    assert "📭" in reply or "No expenses" in reply


# ─── today_summary ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_today_summary(fresh_db):
    parsed = make_parse_result("today_summary")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "today")
    mock_send.assert_called_once()


# ─── week_summary ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_week_summary(fresh_db):
    parsed = make_parse_result("week_summary")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "week")
    mock_send.assert_called_once()


# ─── undo ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_undo_with_expense(fresh_db):
    # First save an expense
    from app.database import get_or_create_user, save_expense
    user = get_or_create_user(fresh_db, PHONE)
    save_expense(fresh_db, user, 500.0, "Groceries", "test", date.today())

    parsed = make_parse_result("undo")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "undo")

    reply = mock_send.call_args[0][1]
    assert "deleted" in reply.lower() or "↩️" in reply
    assert fresh_db.query(Expense).count() == 0


@pytest.mark.asyncio
async def test_handle_undo_empty(fresh_db):
    parsed = make_parse_result("undo")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "undo")
    reply = mock_send.call_args[0][1]
    assert "❌" in reply or "nothing" in reply.lower() or "no expenses" in reply.lower()


# ─── set_budget ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_set_budget(fresh_db):
    parsed = make_parse_result("set_budget", amount=20000.0)
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "set budget 20000")

    from app.database import get_or_create_user
    user = get_or_create_user(fresh_db, PHONE)
    assert user.budget == 20000.0


@pytest.mark.asyncio
async def test_handle_set_budget_zero_sends_warning(fresh_db):
    parsed = make_parse_result("set_budget", amount=0.0)
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "set budget abc")
    reply = mock_send.call_args[0][1]
    assert "⚠️" in reply


# ─── help ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_help_sends_help_text(fresh_db):
    parsed = make_parse_result("help")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "help")
    reply = mock_send.call_args[0][1]
    assert len(reply) > 100


# ─── unknown ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_unknown(fresh_db):
    parsed = make_parse_result("unknown")
    with patch("app.handler.parse_message", return_value=parsed), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "xyzabc 123")
    reply = mock_send.call_args[0][1]
    assert "🤔" in reply or "understand" in reply.lower()


# ─── exception safety ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_message_sends_error_on_crash(fresh_db):
    with patch("app.handler.parse_message", side_effect=RuntimeError("boom")), \
         patch("app.handler.send_whatsapp") as mock_send:
        await handle_message(PHONE, "anything")
    mock_send.assert_called_once()
    reply = mock_send.call_args[0][1]
    assert "⚠️" in reply or "wrong" in reply.lower()
```

---

---

# MODULE 6 — `app/scheduler.py`

## Build Prompt

```
Build the file app/scheduler.py for a WhatsApp expense tracker.

Language: Python 3.14
Imports: app.database, app.reports, app.whatsapp

Requirements:

1. Add `from __future__ import annotations` at top.

2. Single public function:
   async def send_daily_summaries() -> None

3. Logic:
   a. Open a DB session with get_db()
   b. Get all users with get_all_users(db)
   c. For each user:
      - Get today's expenses with get_today_expenses(db, user)
      - If the list is empty: skip (do NOT send a message)
      - If not empty:
          header = f"🌙 *Daily Summary — {datetime.now().strftime('%d %b %Y')}*\n\n"
          body = format_today_summary(expenses, currency=user.currency)
          send_whatsapp(user.phone, header + body)
   d. Handle per-user exceptions individually with try/except inside the loop.
      Log the error, continue to the next user — one failure must not stop others.
   e. Log how many summaries were sent.
   f. Always close the DB in a finally block (outside the user loop).

4. logger = logging.getLogger(__name__)
5. One-line docstring on the function.
```

---

## Test File — `tests/test_scheduler.py`

```python
from __future__ import annotations

import os
import pytest
from datetime import date
from unittest.mock import patch, MagicMock

os.environ.setdefault("GROQ_API_KEY", "test")
os.environ.setdefault("META_ACCESS_TOKEN", "test")
os.environ.setdefault("META_PHONE_NUMBER_ID", "000")
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base, User, Expense, get_or_create_user, save_expense
from app.scheduler import send_daily_summaries


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = Session(engine)
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.mark.asyncio
async def test_sends_summary_to_users_with_expenses(db):
    user = get_or_create_user(db, "923001111111")
    save_expense(db, user, 500.0, "Groceries", "test", date.today())

    with patch("app.scheduler.get_db", return_value=db), \
         patch("app.scheduler.send_whatsapp") as mock_send:
        await send_daily_summaries()

    mock_send.assert_called_once()
    call_phone = mock_send.call_args[0][0]
    assert call_phone == "923001111111"


@pytest.mark.asyncio
async def test_skips_users_with_no_expenses_today(db):
    get_or_create_user(db, "923001111111")  # user exists but no expenses

    with patch("app.scheduler.get_db", return_value=db), \
         patch("app.scheduler.send_whatsapp") as mock_send:
        await send_daily_summaries()

    mock_send.assert_not_called()


@pytest.mark.asyncio
async def test_sends_to_multiple_users(db):
    u1 = get_or_create_user(db, "923001111111")
    u2 = get_or_create_user(db, "923002222222")
    save_expense(db, u1, 500.0, "Groceries", "test", date.today())
    save_expense(db, u2, 800.0, "Transport", "test", date.today())

    with patch("app.scheduler.get_db", return_value=db), \
         patch("app.scheduler.send_whatsapp") as mock_send:
        await send_daily_summaries()

    assert mock_send.call_count == 2
    phones = {call[0][0] for call in mock_send.call_args_list}
    assert "923001111111" in phones
    assert "923002222222" in phones


@pytest.mark.asyncio
async def test_continues_after_per_user_error(db):
    u1 = get_or_create_user(db, "923001111111")
    u2 = get_or_create_user(db, "923002222222")
    save_expense(db, u1, 500.0, "Groceries", "test", date.today())
    save_expense(db, u2, 800.0, "Transport", "test", date.today())

    call_count = 0

    def send_side_effect(phone, message):
        nonlocal call_count
        call_count += 1
        if phone == "923001111111":
            raise RuntimeError("Simulated send failure")

    with patch("app.scheduler.get_db", return_value=db), \
         patch("app.scheduler.send_whatsapp", side_effect=send_side_effect):
        # Must not raise even if one user fails
        await send_daily_summaries()

    # Second user should still have been attempted
    assert call_count == 2


@pytest.mark.asyncio
async def test_summary_message_contains_date(db):
    user = get_or_create_user(db, "923001111111")
    save_expense(db, user, 500.0, "Groceries", "test", date.today())

    with patch("app.scheduler.get_db", return_value=db), \
         patch("app.scheduler.send_whatsapp") as mock_send:
        await send_daily_summaries()

    message = mock_send.call_args[0][1]
    assert "🌙" in message
    assert "Daily Summary" in message


@pytest.mark.asyncio
async def test_no_users_does_not_crash(db):
    with patch("app.scheduler.get_db", return_value=db), \
         patch("app.scheduler.send_whatsapp") as mock_send:
        await send_daily_summaries()
    mock_send.assert_not_called()
```

---

---

# MODULE 7 — `app/main.py`

## Build Prompt

```
Build the file app/main.py for a WhatsApp expense tracker.

Language: Python 3.14
Framework: FastAPI
Scheduler: APScheduler (AsyncIOScheduler)

Requirements:

1. Add `from __future__ import annotations` at top.

2. Load env vars: META_VERIFY_TOKEN (required)

3. Use FastAPI lifespan context manager (not deprecated startup/shutdown events):
   @asynccontextmanager
   async def lifespan(app: FastAPI):
       init_db()
       scheduler = AsyncIOScheduler()
       scheduler.add_job(send_daily_summaries, "cron", hour=16, minute=0)
       scheduler.start()
       yield
       scheduler.shutdown()

   app = FastAPI(title="WhatsApp Expense Tracker", lifespan=lifespan)

4. Endpoint: GET /webhook
   - Query params: hub_mode (alias "hub.mode"), hub_verify_token (alias "hub.verify_token"),
     hub_challenge (alias "hub.challenge")  — use FastAPI Query() with alias
   - If hub_mode == "subscribe" AND hub_verify_token == META_VERIFY_TOKEN:
       return PlainTextResponse(hub_challenge, status_code=200)
   - Else: raise HTTPException(status_code=403, detail="Verification failed")

5. Endpoint: POST /webhook
   - Accept: Request (raw body JSON from Meta)
   - Parse body: data = await request.json()
   - Extract phone + message text from Meta's nested payload:
       entry[0]["changes"][0]["value"]["messages"][0]
       message["type"] must equal "text"
       phone = message["from"]
       text = message["text"]["body"].strip()
   - If payload has no "messages" key (status update): return {"status": "ok"} immediately
   - If message type != "text": return {"status": "ok"} (ignore non-text for now)
   - Dispatch: background_tasks.add_task(handle_message, phone, text)
   - Return: {"status": "ok"}  (always 200, even if parsing fails)
   - Wrap the whole thing in try/except — log errors, still return 200

6. Endpoint: GET /health
   - Returns: {"status": "ok", "service": "whatsapp-expense-tracker"}

7. logger = logging.getLogger(__name__)
8. Docstrings on all endpoint functions.
```

---

## Test File — `tests/test_main.py`

```python
from __future__ import annotations

import os
import json
import pytest
from unittest.mock import patch, AsyncMock

os.environ["META_VERIFY_TOKEN"]    = "my_test_token"
os.environ["META_ACCESS_TOKEN"]    = "test"
os.environ["META_PHONE_NUMBER_ID"] = "000"
os.environ.setdefault("GROQ_API_KEY", "test")
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient

with patch("app.database.init_db"), \
     patch("apscheduler.schedulers.asyncio.AsyncIOScheduler.start"), \
     patch("apscheduler.schedulers.asyncio.AsyncIOScheduler.shutdown"), \
     patch("apscheduler.schedulers.asyncio.AsyncIOScheduler.add_job"):
    from app.main import app

client = TestClient(app)


# ─── /health ─────────────────────────────────────────────────────────────────

def test_health_returns_200():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


# ─── GET /webhook — verification ─────────────────────────────────────────────

def test_webhook_verify_success():
    response = client.get("/webhook", params={
        "hub.mode": "subscribe",
        "hub.verify_token": "my_test_token",
        "hub.challenge": "challenge_abc_123",
    })
    assert response.status_code == 200
    assert response.text == "challenge_abc_123"


def test_webhook_verify_wrong_token():
    response = client.get("/webhook", params={
        "hub.mode": "subscribe",
        "hub.verify_token": "WRONG_TOKEN",
        "hub.challenge": "challenge_abc_123",
    })
    assert response.status_code == 403


def test_webhook_verify_wrong_mode():
    response = client.get("/webhook", params={
        "hub.mode": "unsubscribe",
        "hub.verify_token": "my_test_token",
        "hub.challenge": "challenge_abc_123",
    })
    assert response.status_code == 403


# ─── POST /webhook — incoming messages ───────────────────────────────────────

def make_meta_payload(phone: str, text: str) -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [{
            "id": "entry_id",
            "changes": [{
                "value": {
                    "messaging_product": "whatsapp",
                    "metadata": {"phone_number_id": "000"},
                    "messages": [{
                        "from": phone,
                        "id": "wam_id",
                        "timestamp": "1715000000",
                        "text": {"body": text},
                        "type": "text",
                    }]
                },
                "field": "messages"
            }]
        }]
    }


def test_webhook_post_returns_200():
    payload = make_meta_payload("923001234567", "Spent 1200 on groceries")
    with patch("app.main.handle_message", new_callable=AsyncMock):
        response = client.post("/webhook", json=payload)
    assert response.status_code == 200


def test_webhook_post_dispatches_handle_message():
    payload = make_meta_payload("923001234567", "monthly report")
    with patch("app.main.handle_message", new_callable=AsyncMock) as mock_handler:
        client.post("/webhook", json=payload)
    # Background task was registered (TestClient runs them synchronously)
    mock_handler.assert_called_once_with("923001234567", "monthly report")


def test_webhook_post_status_update_returns_ok():
    """Payloads without 'messages' key (delivery receipts) must return 200."""
    payload = {
        "object": "whatsapp_business_account",
        "entry": [{
            "changes": [{
                "value": {
                    "statuses": [{"id": "wam_id", "status": "delivered"}]
                }
            }]
        }]
    }
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200


def test_webhook_post_non_text_message_returns_ok():
    """Image/audio messages must be ignored gracefully."""
    payload = {
        "object": "whatsapp_business_account",
        "entry": [{
            "changes": [{
                "value": {
                    "messages": [{
                        "from": "923001234567",
                        "type": "image",
                        "image": {"id": "img123"}
                    }]
                }
            }]
        }]
    }
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200


def test_webhook_post_malformed_body_returns_200():
    """Even a totally broken payload must return 200 (so Meta doesn't retry)."""
    with patch("app.main.handle_message", new_callable=AsyncMock):
        response = client.post("/webhook", json={"garbage": True})
    assert response.status_code == 200


def test_webhook_post_handle_message_exception_still_returns_200():
    """A crash in handle_message must not break the 200 response."""
    payload = make_meta_payload("923001234567", "anything")
    with patch("app.main.handle_message", side_effect=RuntimeError("boom")):
        response = client.post("/webhook", json=payload)
    assert response.status_code == 200
```

---

## Quick-Start: Running All Tests

```bash
# 1. Install deps
pip install -r requirements.txt pytest pytest-asyncio

# 2. Copy env file
cp .env.example .env

# 3. Run one module at a time (recommended build order)
pytest tests/test_database.py     -v   # Module 1
pytest tests/test_ai_processor.py -v   # Module 2
pytest tests/test_whatsapp.py     -v   # Module 3
pytest tests/test_reports.py      -v   # Module 4
pytest tests/test_handler.py      -v   # Module 5
pytest tests/test_scheduler.py    -v   # Module 6
pytest tests/test_main.py         -v   # Module 7

# 4. Run everything
pytest tests/ -v
```

> **Important:** Tests use mocks for all external services (Groq, Meta API).
> No real API calls are made during testing.
> Set `DATABASE_URL=sqlite:///:memory:` is injected by each test file automatically.
