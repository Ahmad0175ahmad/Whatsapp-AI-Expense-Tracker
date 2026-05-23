from __future__ import annotations

import os
from unittest.mock import (
    AsyncMock,
    patch,
)

import pytest
from fastapi.testclient import (
    TestClient,
)

os.environ[
    "META_VERIFY_TOKEN"
] = "my_test_token"

os.environ[
    "META_ACCESS_TOKEN"
] = "test"

os.environ[
    "META_PHONE_NUMBER_ID"
] = "000"

os.environ.setdefault(
    "GROQ_API_KEY",
    "test",
)

os.environ[
    "DATABASE_URL"
] = "sqlite:///:memory:"

with patch(
    "app.database.init_db"
), patch(
    "apscheduler.schedulers.asyncio."
    "AsyncIOScheduler.start"
), patch(
    "apscheduler.schedulers.asyncio."
    "AsyncIOScheduler.shutdown"
), patch(
    "apscheduler.schedulers.asyncio."
    "AsyncIOScheduler.add_job"
):

    from app.main import app

client = TestClient(app)


# ─────────────────────────────────────────────
# /health
# ─────────────────────────────────────────────

def test_health_returns_200():
    response = client.get(
        "/health"
    )

    assert (
        response.status_code == 200
    )

    assert (
        response.json()["status"]
        == "ok"
    )


# ─────────────────────────────────────────────
# GET /webhook
# ─────────────────────────────────────────────

def test_webhook_verify_success():
    response = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token":
                "my_test_token",
            "hub.challenge":
                "challenge_abc_123",
        },
    )

    assert (
        response.status_code == 200
    )

    assert (
        response.text
        == "challenge_abc_123"
    )


def test_webhook_verify_wrong_token():
    response = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token":
                "WRONG_TOKEN",
            "hub.challenge":
                "challenge_abc_123",
        },
    )

    assert (
        response.status_code == 403
    )


def test_webhook_verify_wrong_mode():
    response = client.get(
        "/webhook",
        params={
            "hub.mode":
                "unsubscribe",
            "hub.verify_token":
                "my_test_token",
            "hub.challenge":
                "challenge_abc_123",
        },
    )

    assert (
        response.status_code == 403
    )


# ─────────────────────────────────────────────
# POST /webhook
# ─────────────────────────────────────────────

def make_meta_payload(
    phone: str,
    text: str,
) -> dict:
    return {
        "object":
            "whatsapp_business_account",
        "entry": [
            {
                "id": "entry_id",
                "changes": [
                    {
                        "value": {
                            "messaging_product":
                                "whatsapp",
                            "metadata": {
                                "phone_number_id":
                                    "000"
                            },
                            "messages": [
                                {
                                    "from":
                                        phone,
                                    "id":
                                        "wam_id",
                                    "timestamp":
                                        "1715000000",
                                    "text": {
                                        "body":
                                            text
                                    },
                                    "type":
                                        "text",
                                }
                            ],
                        },
                        "field":
                            "messages",
                    }
                ],
            }
        ],
    }


def test_webhook_post_returns_200():
    payload = make_meta_payload(
        "923001234567",
        "Spent 1200 on groceries",
    )

    with patch(
        "app.main.handle_message",
        new_callable=AsyncMock,
    ):
        response = client.post(
            "/webhook",
            json=payload,
        )

    assert (
        response.status_code == 200
    )


def test_webhook_post_dispatches_handle_message():
    payload = make_meta_payload(
        "923001234567",
        "monthly report",
    )

    with patch(
        "app.main.handle_message",
        new_callable=AsyncMock,
    ) as mock_handler:

        client.post(
            "/webhook",
            json=payload,
        )

    mock_handler.assert_called_once_with(
        "923001234567",
        "monthly report",
    )


def test_webhook_post_status_update_returns_ok():
    payload = {
        "object":
            "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "statuses": [
                                {
                                    "id":
                                        "wam_id",
                                    "status":
                                        "delivered",
                                }
                            ]
                        }
                    }
                ]
            }
        ],
    }

    response = client.post(
        "/webhook",
        json=payload,
    )

    assert (
        response.status_code == 200
    )


def test_webhook_post_non_text_message_returns_ok():
    payload = {
        "object":
            "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "from":
                                        "923001234567",
                                    "type":
                                        "image",
                                    "image": {
                                        "id":
                                            "img123"
                                    },
                                }
                            ]
                        }
                    }
                ]
            }
        ],
    }

    response = client.post(
        "/webhook",
        json=payload,
    )

    assert (
        response.status_code == 200
    )


def test_webhook_post_malformed_body_returns_200():
    with patch(
        "app.main.handle_message",
        new_callable=AsyncMock,
    ):
        response = client.post(
            "/webhook",
            json={
                "garbage": True
            },
        )

    assert (
        response.status_code == 200
    )


def test_webhook_post_handle_message_exception_still_returns_200():
    payload = make_meta_payload(
        "923001234567",
        "anything",
    )

    with patch(
        "app.main.handle_message",
        side_effect=RuntimeError(
            "boom"
        ),
    ):
        response = client.post(
            "/webhook",
            json=payload,
        )

    assert (
        response.status_code == 200
    )