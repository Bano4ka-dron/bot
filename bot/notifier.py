"""Формирование и отправка сообщений."""
from __future__ import annotations

import html
import logging
from datetime import datetime, timedelta, timezone

from . import config, db, telegram

log = logging.getLogger("bot.notifier")

_MONTHS_RU = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]


def _fmt_dt(dt: datetime) -> str:
    """UTC → Europe/Kaliningrad (UTC+2)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(timezone(timedelta(hours=2)))
    return f"{local.day} {_MONTHS_RU[local.month - 1]} {local.year}, {local:%H:%M}"


def _event_block(order: dict, with_date_end: bool = True) -> list[str]:
    lines = [f"<b>{html.escape(order['title'])}</b>"]
    if order.get("date_start"):
        lines.append(f"🗓 {_fmt_dt(order['date_start'])}")
        if (
            with_date_end
            and order.get("date_end")
            and order["date_end"] != order["date_start"]
        ):
            lines.append(f"    по {_fmt_dt(order['date_end'])}")
    if order.get("venue"):
        lines.append(f"📍 {html.escape(order['venue'])}")
    return lines


# ---------------------------------------------------------------
# order_paid
# ---------------------------------------------------------------
def send_order_paid(order: dict) -> None:
    chat_id = order["telegram_chat_id"]
    tickets = db.get_order_tickets(order["id"])
    if not tickets:
        # Оплачен, но билетов нет — не должно случаться, но не падаем
        return

    lines = [
        "🎫 <b>Оплата получена</b>",
        f"Заказ <code>{html.escape(order['number'])}</code>",
        "",
        *_event_block(order),
        "",
        "Ваши билеты:",
    ]
    for t in tickets:
        tt = t.get("ticket_type_name") or "Билет"
        lines.append(f"• {html.escape(tt)} — <code>{html.escape(t['code'])}</code>")
        lines.append(f'  <a href="{config.FRONTEND_URL}/t/{t["code"]}">открыть билет</a>')
    lines += ["", "Покажите QR-код на входе."]

    ok = telegram.send_message(chat_id, "\n".join(lines))
    db.log_notification(chat_id, "order_paid", order["id"], ok)

    # QR-картинки — по одному sendPhoto на билет
    for t in tickets:
        try:
            png = telegram.generate_qr_png(t["code"])
            caption = (
                f"<b>{html.escape(order['title'])}</b>\n"
                f"<code>{html.escape(t['code'])}</code>"
            )
            telegram.send_photo(chat_id, png, caption)
        except Exception:
            log.exception("QR send failed for ticket %s", t["id"])


# ---------------------------------------------------------------
# reminder (24h / 2h)
# ---------------------------------------------------------------
def send_reminder(order: dict, kind: str) -> None:
    chat_id = order["telegram_chat_id"]
    tickets = db.get_order_tickets(order["id"])

    if kind == "24h":
        header = "⏰ Напоминаем: событие уже <b>завтра</b>"
    elif kind == "2h":
        header = "⏰ Событие начнётся <b>через 2 часа</b>"
    else:
        raise ValueError(f"unknown reminder kind: {kind}")

    lines = [header, "", *_event_block(order, with_date_end=False)]
    if tickets:
        lines += ["", "Ваши билеты:"]
        for t in tickets:
            lines.append(f"• <code>{html.escape(t['code'])}</code>")
    lines += [
        "",
        f'<a href="{config.FRONTEND_URL}/event/{order["slug"]}">Открыть событие</a>',
    ]

    ok = telegram.send_message(chat_id, "\n".join(lines))
    db.log_notification(chat_id, f"reminder_{kind}", order["id"], ok)