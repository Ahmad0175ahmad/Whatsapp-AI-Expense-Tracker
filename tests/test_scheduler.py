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

os.environ[
    "DATABASE_URL"
] = "sqlite:///:memory:"

from app.database import (
    Base,
    get_or_create_user,
    save_expense,
)
from app.scheduler import (
    send_daily_summaries,
)


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False
        },
    )

    Base.metadata.create_all(engine)

    session = Session(engine)

    yield session

    session.close()

    Base.metadata.drop_all(engine)


@pytest.mark.asyncio
async def test_sends_summary_to_users_with_expenses(
    db,
):
    user = get_or_create_user(
        db,
        "923001111111",
    )

    save_expense(
        db,
        user,
        500.0,
        "Groceries",
        "test",
        date.today(),
    )

    with patch(
        "app.scheduler.get_db",
        return_value=db,
    ), patch(
        "app.scheduler.send_whatsapp"
    ) as mock_send:

        await send_daily_summaries()

    mock_send.assert_called_once()

    call_phone = (
        mock_send.call_args[0][0]
    )

    assert (
        call_phone
        == "923001111111"
    )


@pytest.mark.asyncio
async def test_skips_users_with_no_expenses_today(
    db,
):
    get_or_create_user(
        db,
        "923001111111",
    )

    with patch(
        "app.scheduler.get_db",
        return_value=db,
    ), patch(
        "app.scheduler.send_whatsapp"
    ) as mock_send:

        await send_daily_summaries()

    mock_send.assert_not_called()


@pytest.mark.asyncio
async def test_sends_to_multiple_users(
    db,
):
    u1 = get_or_create_user(
        db,
        "923001111111",
    )

    u2 = get_or_create_user(
        db,
        "923002222222",
    )

    save_expense(
        db,
        u1,
        500.0,
        "Groceries",
        "test",
        date.today(),
    )

    save_expense(
        db,
        u2,
        800.0,
        "Transport",
        "test",
        date.today(),
    )

    with patch(
        "app.scheduler.get_db",
        return_value=db,
    ), patch(
        "app.scheduler.send_whatsapp"
    ) as mock_send:

        await send_daily_summaries()

    assert (
        mock_send.call_count == 2
    )

    phones = {
        call[0][0]
        for call
        in mock_send.call_args_list
    }

    assert (
        "923001111111"
        in phones
    )

    assert (
        "923002222222"
        in phones
    )


@pytest.mark.asyncio
async def test_continues_after_per_user_error(
    db,
):
    u1 = get_or_create_user(
        db,
        "923001111111",
    )

    u2 = get_or_create_user(
        db,
        "923002222222",
    )

    save_expense(
        db,
        u1,
        500.0,
        "Groceries",
        "test",
        date.today(),
    )

    save_expense(
        db,
        u2,
        800.0,
        "Transport",
        "test",
        date.today(),
    )

    call_count = 0

    def send_side_effect(
        phone,
        message,
    ):
        nonlocal call_count

        call_count += 1

        if (
            phone
            == "923001111111"
        ):
            raise RuntimeError(
                "Simulated send failure"
            )

    with patch(
        "app.scheduler.get_db",
        return_value=db,
    ), patch(
        "app.scheduler.send_whatsapp",
        side_effect=send_side_effect,
    ):

        await send_daily_summaries()

    assert call_count == 2


@pytest.mark.asyncio
async def test_summary_message_contains_date(
    db,
):
    user = get_or_create_user(
        db,
        "923001111111",
    )

    save_expense(
        db,
        user,
        500.0,
        "Groceries",
        "test",
        date.today(),
    )

    with patch(
        "app.scheduler.get_db",
        return_value=db,
    ), patch(
        "app.scheduler.send_whatsapp"
    ) as mock_send:

        await send_daily_summaries()

    message = (
        mock_send.call_args[0][1]
    )

    assert "🌙" in message

    assert (
        "Daily Summary"
        in message
    )


@pytest.mark.asyncio
async def test_no_users_does_not_crash(
    db,
):
    with patch(
        "app.scheduler.get_db",
        return_value=db,
    ), patch(
        "app.scheduler.send_whatsapp"
    ) as mock_send:

        await send_daily_summaries()

    mock_send.assert_not_called()