"""/start, /stop, /help."""
from __future__ import annotations

import html
import logging

from . import db, telegram

log = logging.getLogger("bot.handlers")

HELP_TEXT = (
    "Команды:\n"
    "/start &lt;токен&gt; — привязать аккаунт по ссылке из личного кабинета\n"
    "/stop — отвязать этот чат\n"
    "/help — справка"
)


def handle_update(update: dict) -> None:
    message = update.get("message") or update.get("edited_message")
    if not message:
        return
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()
    if not chat_id or not text:
        return
    chat_id = str(chat_id)

    if text.startswith("/start"):
        _on_start(chat_id, text)
    elif text.startswith("/stop"):
        _on_stop(chat_id)
    elif text.startswith("/help") or text.startswith("/?"):
        telegram.send_message(chat_id, HELP_TEXT)
    else:
        telegram.send_message(chat_id, "Не понимаю команду. Введите /help.")


def _on_start(chat_id: str, text: str) -> None:
    parts = text.split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""

    if not payload:
        telegram.send_message(
            chat_id,
            "Это бот арт-пространства «Ворота».\n"
            "Чтобы получать билеты и напоминания, привяжите аккаунт на сайте: "
            "личный кабинет → «Привязать Telegram».",
        )
        return

    user = db.link_user(chat_id, payload)
    if user is None:
        telegram.send_message(
            chat_id,
            "Ссылка недействительна или истекла (действует 15 минут). "
            "Запросите новую в личном кабинете на сайте.",
        )
        return

    telegram.send_message(
        chat_id,
        f"✅ Аккаунт <b>{html.escape(user['email'])}</b> привязан.\n"
        "Теперь сюда придут билеты после оплаты и напоминания за 24 часа и за 2 часа до события.",
    )
    log.info("linked chat %s → user %s", chat_id, user["id"])


def _on_stop(chat_id: str) -> None:
    email = db.unlink_user(chat_id)
    if email is None:
        telegram.send_message(chat_id, "Этот чат не привязан к аккаунту.")
        return
    telegram.send_message(
        chat_id,
        f"Уведомления для <b>{html.escape(email)}</b> отключены. "
        "Привязать снова — в личном кабинете на сайте.",
    )
    log.info("unlinked chat %s (was %s)", chat_id, email)