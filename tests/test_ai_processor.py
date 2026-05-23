from __future__ import annotations

import json
import os
from unittest.mock import MagicMock, patch

import pytest

os.environ["GROQ_API_KEY"] = "test-key-not-real"

from app.ai_processor import (
    CATEGORIES,
    INTENT_BUDGET,
    INTENT_EXPENSE,
    INTENT_HELP,
    INTENT_QUERY,
    INTENT_REPORT,
    INTENT_TODAY,
    INTENT_UNDO,
    INTENT_UNKNOWN,
    INTENT_WEEK,
    answer_custom_query,
    parse_message,
)


def mock_groq_response(json_dict: dict):
    """Create mocked Groq response."""

    mock_msg = MagicMock()
    mock_msg.content = json.dumps(json_dict)

    mock_choice = MagicMock()
    mock_choice.message = mock_msg

    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    return mock_completion


# ─────────────────────────────────────────────────────────────
# Intent Constants
# ─────────────────────────────────────────────────────────────

def test_intent_constants_are_strings():
    assert INTENT_EXPENSE == "add_expense"
    assert INTENT_REPORT == "monthly_report"
    assert INTENT_TODAY == "today_summary"
    assert INTENT_WEEK == "week_summary"
    assert INTENT_QUERY == "custom_query"
    assert INTENT_UNDO == "undo"
    assert INTENT_BUDGET == "set_budget"
    assert INTENT_HELP == "help"
    assert INTENT_UNKNOWN == "unknown"


def test_categories_defined():
    assert isinstance(CATEGORIES, list)
    assert len(CATEGORIES) == 10
    assert "Groceries" in CATEGORIES


# ─────────────────────────────────────────────────────────────
# parse_message Happy Paths
# ─────────────────────────────────────────────────────────────

def test_parse_expense_basic():
    payload = {
        "intent": "add_expense",
        "amount": 1200.0,
        "category": "Groceries",
        "description": "groceries",
        "date": "2025-05-13",
        "confidence": 0.99,
    }

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message(
            "Spent 1200 on groceries"
        )

    assert result["intent"] == INTENT_EXPENSE
    assert result["amount"] == 1200.0
    assert result["category"] == "Groceries"
    assert "date" in result
    assert result["confidence"] > 0


def test_parse_expense_amount_as_float():
    payload = {
        "intent": "add_expense",
        "amount": 800.0,
        "category": "Transport",
        "description": "petrol",
        "date": "2025-05-13",
        "confidence": 0.95,
    }

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message("Petrol 800")

    assert isinstance(result["amount"], float)


def test_parse_monthly_report():
    payload = {"intent": "monthly_report"}

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message("monthly report")

    assert result["intent"] == INTENT_REPORT


def test_parse_today():
    payload = {"intent": "today_summary"}

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message("today")

    assert result["intent"] == INTENT_TODAY


def test_parse_week():
    payload = {"intent": "week_summary"}

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message("this week")

    assert result["intent"] == INTENT_WEEK


def test_parse_undo():
    payload = {"intent": "undo"}

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message("undo")

    assert result["intent"] == INTENT_UNDO


def test_parse_budget():
    payload = {
        "intent": "set_budget",
        "amount": 20000.0,
    }

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message(
            "set budget 20000"
        )

    assert result["intent"] == INTENT_BUDGET
    assert result["amount"] == 20000.0


def test_parse_help():
    payload = {"intent": "help"}

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message("help")

    assert result["intent"] == INTENT_HELP


def test_parse_custom_query():
    payload = {
        "intent": "custom_query",
        "query": "how much on food this week?",
    }

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_groq_response(payload),
    ):
        result = parse_message(
            "How much did I spend on food this week?"
        )

    assert result["intent"] == INTENT_QUERY
    assert "query" in result


# ─────────────────────────────────────────────────────────────
# parse_message Error Handling
# ─────────────────────────────────────────────────────────────

def test_parse_message_bad_json_returns_unknown():
    mock_msg = MagicMock()
    mock_msg.content = "this is not json at all!!"

    mock_choice = MagicMock()
    mock_choice.message = mock_msg

    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_completion,
    ):
        result = parse_message("some message")

    assert result["intent"] == INTENT_UNKNOWN


def test_parse_message_api_exception_returns_unknown():
    with patch(
        "app.ai_processor.client.chat.completions.create",
        side_effect=Exception("API down"),
    ):
        result = parse_message(
            "Spent 500 on lunch"
        )

    assert result["intent"] == INTENT_UNKNOWN


def test_parse_message_never_raises():
    with patch(
        "app.ai_processor.client.chat.completions.create",
        side_effect=RuntimeError("unexpected"),
    ):
        try:
            result = parse_message(
                "random text"
            )

            assert result["intent"] == INTENT_UNKNOWN

        except Exception:
            pytest.fail(
                "parse_message raised exception"
            )


# ─────────────────────────────────────────────────────────────
# answer_custom_query
# ─────────────────────────────────────────────────────────────

def test_answer_custom_query_returns_string():
    mock_msg = MagicMock()

    mock_msg.content = (
        "You spent Rs 3,200 on food this month."
    )

    mock_choice = MagicMock()
    mock_choice.message = mock_msg

    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch(
        "app.ai_processor.client.chat.completions.create",
        return_value=mock_completion,
    ):
        result = answer_custom_query(
            "How much on food?",
            (
                "2025-05-13 | Food & Dining | "
                "Rs 350 | lunch\n"
                "2025-05-12 | Food & Dining | "
                "Rs 450 | dinner"
            ),
        )

    assert isinstance(result, str)
    assert len(result) > 0


def test_answer_custom_query_exception_returns_fallback():
    with patch(
        "app.ai_processor.client.chat.completions.create",
        side_effect=Exception("network error"),
    ):
        result = answer_custom_query(
            "some question",
            "some data",
        )

    assert isinstance(result, str)

    assert (
        "sorry" in result.lower()
        or "couldn't" in result.lower()
    )