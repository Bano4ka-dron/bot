"""Тонкий клиент Telegram Bot API."""
from __future__ import annotations

import io
import logging
from typing import Optional

import httpx
import qrcode

from . import config

log = logging.getLogger("bot.telegram")

_API = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}"


def send_message(chat_id: str, text: str) -> bool:
    try:
        r = httpx.post(
            f"{_API}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=10,
        )
        if r.status_code == 200 and r.json().get("ok"):
            return True
        log.warning("sendMessage failed: %s %s", r.status_code, r.text[:300])
        return False
    except Exception:
        log.exception("sendMessage exception")
        return False


def send_photo(chat_id: str, png_bytes: bytes, caption: str) -> bool:
    try:
        r = httpx.post(
            f"{_API}/sendPhoto",
            data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
            files={"photo": ("qr.png", png_bytes, "image/png")},
            timeout=15,
        )
        if r.status_code == 200 and r.json().get("ok"):
            return True
        log.warning("sendPhoto failed: %s %s", r.status_code, r.text[:300])
        return False
    except Exception:
        log.exception("sendPhoto exception")
        return False


def get_updates(offset: Optional[int] = None, timeout: int = 25) -> list[dict]:
    params = {"timeout": timeout, "allowed_updates": ["message", "edited_message"]}
    if offset is not None:
        params["offset"] = offset
    try:
        r = httpx.post(f"{_API}/getUpdates", json=params, timeout=timeout + 5)
        if r.status_code == 200:
            data = r.json()
            if data.get("ok"):
                return data.get("result", [])
    except httpx.ReadTimeout:
        return []
    except Exception:
        log.exception("getUpdates exception")
    return []


def generate_qr_png(data: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        box_size=8,
        border=2,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()