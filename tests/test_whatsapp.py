from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import httpx
import pytest

os.environ["META_ACCESS_TOKEN"] = "test-token"
os.environ["META_PHONE_NUMBER_ID"] = "1234567890"

from app.whatsapp import send_whatsapp


def make_response(
    status_code: int,
    json_body: dict | None = None,
) -> MagicMock:
    """Create mocked HTTP response."""

    mock_resp = MagicMock(spec=httpx.Response)

    mock_resp.status_code = status_code
    mock_resp.json.return_value = json_body or {}
    mock_resp.text = str(json_body)

    if status_code >= 400:
        mock_resp.raise_for_status.side_effect = (
            httpx.HTTPStatusError(
                message=f"HTTP {status_code}",
                request=MagicMock(),
                response=mock_resp,
            )
        )
    else:
        mock_resp.raise_for_status.return_value = None

    return mock_resp


# ─────────────────────────────────────────────────────────────
# Happy Path
# ─────────────────────────────────────────────────────────────

def test_send_whatsapp_success():
    """Should not raise on 200."""

    with patch(
        "httpx.post",
        return_value=make_response(
            200,
            {"messages": [{"id": "wam_id"}]},
        ),
    ) as mock_post:

        send_whatsapp(
            "923001234567",
            "Hello!",
        )

    mock_post.assert_called_once()


def test_send_whatsapp_correct_payload():
    """Payload must match Meta API spec."""

    with patch(
        "httpx.post",
        return_value=make_response(200),
    ) as mock_post:

        send_whatsapp(
            "923001234567",
            "Test message",
        )

    call_kwargs = mock_post.call_args.kwargs

    payload = call_kwargs["json"]

    assert payload["messaging_product"] == "whatsapp"

    assert payload["recipient_type"] == "individual"

    assert payload["to"] == "923001234567"

    assert payload["type"] == "text"

    assert (
        payload["text"]["body"]
        == "Test message"
    )


def test_send_whatsapp_correct_headers():
    """Must include Bearer auth header."""

    with patch(
        "httpx.post",
        return_value=make_response(200),
    ) as mock_post:

        send_whatsapp(
            "923001234567",
            "Test",
        )

    headers = mock_post.call_args.kwargs[
        "headers"
    ]

    assert "Authorization" in headers

    assert headers[
        "Authorization"
    ].startswith("Bearer ")

    assert (
        headers["Content-Type"]
        == "application/json"
    )


def test_send_whatsapp_truncates_long_message():
    """Messages over 4096 chars must be truncated."""

    long_msg = "A" * 5000

    with patch(
        "httpx.post",
        return_value=make_response(200),
    ) as mock_post:

        send_whatsapp(
            "923001234567",
            long_msg,
        )

    payload = mock_post.call_args.kwargs[
        "json"
    ]

    assert (
        len(payload["text"]["body"])
        <= 4096
    )


# ─────────────────────────────────────────────────────────────
# Error Handling
# ─────────────────────────────────────────────────────────────

def test_send_whatsapp_http_error_does_not_raise():
    """HTTP errors must never raise."""

    with patch(
        "httpx.post",
        return_value=make_response(
            400,
            {
                "error": {
                    "message": "bad request"
                }
            },
        ),
    ):
        try:
            send_whatsapp(
                "923001234567",
                "Hello",
            )

        except Exception:
            pytest.fail(
                "send_whatsapp raised on HTTP error"
            )


def test_send_whatsapp_401_does_not_raise():
    with patch(
        "httpx.post",
        return_value=make_response(401),
    ):
        try:
            send_whatsapp(
                "923001234567",
                "Hello",
            )

        except Exception:
            pytest.fail(
                "send_whatsapp raised on 401"
            )


def test_send_whatsapp_timeout_does_not_raise():
    with patch(
        "httpx.post",
        side_effect=httpx.TimeoutException(
            "timed out"
        ),
    ):
        try:
            send_whatsapp(
                "923001234567",
                "Hello",
            )

        except Exception:
            pytest.fail(
                "send_whatsapp raised on timeout"
            )


def test_send_whatsapp_connection_error_does_not_raise():
    with patch(
        "httpx.post",
        side_effect=httpx.ConnectError(
            "refused"
        ),
    ):
        try:
            send_whatsapp(
                "923001234567",
                "Hello",
            )

        except Exception:
            pytest.fail(
                "send_whatsapp raised on connection error"
            )


def test_send_whatsapp_unexpected_exception_does_not_raise():
    with patch(
        "httpx.post",
        side_effect=RuntimeError(
            "something unexpected"
        ),
    ):
        try:
            send_whatsapp(
                "923001234567",
                "Hello",
            )

        except Exception:
            pytest.fail(
                "send_whatsapp raised on unexpected error"
            )


def test_send_whatsapp_returns_none():
    with patch(
        "httpx.post",
        return_value=make_response(200),
    ):
        result = send_whatsapp(
            "923001234567",
            "Hi",
        )

    assert result is None