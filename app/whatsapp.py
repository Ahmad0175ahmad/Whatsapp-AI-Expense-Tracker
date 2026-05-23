from __future__ import annotations

import logging
import os

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

META_ACCESS_TOKEN = os.environ.get(
    "META_ACCESS_TOKEN",
    ""
)

META_PHONE_NUMBER_ID = os.environ.get(
    "META_PHONE_NUMBER_ID",
    ""
)
print("META_PHONE_NUMBER_ID =", META_PHONE_NUMBER_ID)

META_API_URL = (
    f"https://graph.facebook.com/v18.0/"
    f"{META_PHONE_NUMBER_ID}/messages"
)


def send_whatsapp(
    to_phone: str,
    message: str,
) -> None:
    """Send a WhatsApp message using Meta Cloud API."""

    try:
        message = message[:4096]

        headers = {
            "Authorization": (
                f"Bearer {META_ACCESS_TOKEN}"
            ),
            "Content-Type": "application/json",
        }

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "text",
            "text": {
                "body": message,
                "preview_url": False,
            },
        }

        response = httpx.post(
            META_API_URL,
            headers=headers,
            json=payload,
            timeout=10.0,
        )

        response.raise_for_status()

        logger.info(
            "Sent to %s, status %s",
            to_phone,
            response.status_code,
        )

    except httpx.HTTPStatusError as exc:
        logger.exception(
            "WhatsApp HTTP error: %s | Body: %s",
            exc.response.status_code,
            exc.response.text,
        )

    except httpx.RequestError as exc:
        logger.exception(
            "WhatsApp request error: %s",
            exc,
        )

    except Exception as exc:
        logger.exception(
            "Unexpected WhatsApp error: %s",
            exc,
        )

    return None