from __future__ import annotations

import os
from datetime import date
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

os.environ.setdefault(
    "GROQ_API_KEY",
    "test",
)

os.environ.setdefault(
    "META_ACCESS_TOKEN",
    "test",
)

os.environ.setdefault(
    "META_PHONE_NUMBER_ID",
    "000",
)

os.environ.setdefault(
    "META_VERIFY_TOKEN",
    "test",
)

os.environ[
    "DATABASE_URL"
] = "sqlite:///:memory:"

from app.database import (
    Base,
    Expense,
)

with patch(
    "app.whatsapp.send_whatsapp"
):
    from app.handler import (
        handle_message,
    )

PHONE = "923001234567"


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    """Fresh DB for every test."""

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False
        },
    )

    Base.metadata.create_all(engine)

    session = Session(engine)

    monkeypatch.setattr(
        "app.handler.get_db",
        lambda: session,
    )

    yield session

    session.close()

    Base.metadata.drop_all(engine)


def make_parse_result(
    intent: str,
    **kwargs,
):
    """Create parse result."""

    return {
        "intent": intent,
        **kwargs,
    }


# ─────────────────────────────────────────────
# add_expense
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_expense_saves_to_db(
    fresh_db,
):
    parsed = make_parse_result(
        "add_expense",
        amount=1200.0,
        category="Groceries",
        description="groceries",
        date=date.today().isoformat(),
        confidence=0.99,
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ):

        await handle_message(
            PHONE,
            "Spent 1200 on groceries",
        )

    expenses = (
        fresh_db.query(Expense).all()
    )

    assert len(expenses) == 1

    assert (
        expenses[0].amount == 1200.0
    )

    assert (
        expenses[0].category
        == "Groceries"
    )


@pytest.mark.asyncio
async def test_handle_expense_sends_confirmation(
    fresh_db,
):
    parsed = make_parse_result(
        "add_expense",
        amount=800.0,
        category="Transport",
        description="petrol",
        date=date.today().isoformat(),
        confidence=0.95,
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "Petrol 800",
        )

    mock_send.assert_called_once()

    reply = (
        mock_send.call_args[0][1]
    )

    assert "✅" in reply

    assert (
        "Transport" in reply
        or "800" in reply
    )


@pytest.mark.asyncio
async def test_handle_expense_zero_amount_sends_warning(
    fresh_db,
):
    parsed = make_parse_result(
        "add_expense",
        amount=0.0,
        category="Other",
        description="",
        date=date.today().isoformat(),
        confidence=0.3,
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "bought something",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert "⚠️" in reply

    expenses = (
        fresh_db.query(Expense).all()
    )

    assert len(expenses) == 0


# ─────────────────────────────────────────────
# monthly_report
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_monthly_report_sends_message(
    fresh_db,
):
    parsed = make_parse_result(
        "monthly_report"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "monthly report",
        )

    mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_handle_monthly_report_empty(
    fresh_db,
):
    parsed = make_parse_result(
        "monthly_report"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "monthly report",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert (
        "📭" in reply
        or "No expenses" in reply
    )


# ─────────────────────────────────────────────
# today_summary
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_today_summary(
    fresh_db,
):
    parsed = make_parse_result(
        "today_summary"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "today",
        )

    mock_send.assert_called_once()


# ─────────────────────────────────────────────
# week_summary
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_week_summary(
    fresh_db,
):
    parsed = make_parse_result(
        "week_summary"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "week",
        )

    mock_send.assert_called_once()


# ─────────────────────────────────────────────
# undo
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_undo_with_expense(
    fresh_db,
):
    from app.database import (
        get_or_create_user,
        save_expense,
    )

    user = get_or_create_user(
        fresh_db,
        PHONE,
    )

    save_expense(
        fresh_db,
        user,
        500.0,
        "Groceries",
        "test",
        date.today(),
    )

    parsed = make_parse_result(
        "undo"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "undo",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert (
        "deleted" in reply.lower()
        or "↩️" in reply
    )

    assert (
        fresh_db.query(Expense)
        .count()
        == 0
    )


@pytest.mark.asyncio
async def test_handle_undo_empty(
    fresh_db,
):
    parsed = make_parse_result(
        "undo"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "undo",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert (
        "❌" in reply
        or "nothing"
        in reply.lower()
        or "no expenses"
        in reply.lower()
    )


# ─────────────────────────────────────────────
# set_budget
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_set_budget(
    fresh_db,
):
    parsed = make_parse_result(
        "set_budget",
        amount=20000.0,
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ):

        await handle_message(
            PHONE,
            "set budget 20000",
        )

    from app.database import (
        get_or_create_user,
    )

    user = get_or_create_user(
        fresh_db,
        PHONE,
    )

    assert (
        user.budget == 20000.0
    )


@pytest.mark.asyncio
async def test_handle_set_budget_zero_sends_warning(
    fresh_db,
):
    parsed = make_parse_result(
        "set_budget",
        amount=0.0,
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "set budget abc",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert "⚠️" in reply


# ─────────────────────────────────────────────
# help
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_help_sends_help_text(
    fresh_db,
):
    parsed = make_parse_result(
        "help"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "help",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert len(reply) > 100


# ─────────────────────────────────────────────
# unknown
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_unknown(
    fresh_db,
):
    parsed = make_parse_result(
        "unknown"
    )

    with patch(
        "app.handler.parse_message",
        return_value=parsed,
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "xyzabc 123",
        )

    reply = (
        mock_send.call_args[0][1]
    )

    assert (
        "🤔" in reply
        or "understand"
        in reply.lower()
    )


# ─────────────────────────────────────────────
# exception safety
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_handle_message_sends_error_on_crash(
    fresh_db,
):
    with patch(
        "app.handler.parse_message",
        side_effect=RuntimeError(
            "boom"
        ),
    ), patch(
        "app.handler.send_whatsapp"
    ) as mock_send:

        await handle_message(
            PHONE,
            "anything",
        )

    mock_send.assert_called_once()

    reply = (
        mock_send.call_args[0][1]
    )

    assert (
        "⚠️" in reply
        or "wrong"
        in reply.lower()
    )