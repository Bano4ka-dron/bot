"""Обёртки для APScheduler."""
from __future__ import annotations

import logging

from . import db, notifier

log = logging.getLogger("bot.jobs")


def process_order_paid() -> int:
    pending = db.find_pending_order_paid()
    for order in pending:
        try:
            notifier.send_order_paid(order)
        except Exception:
            log.exception("order_paid failed for order %s", order["id"])
    if pending:
        log.info("order_paid: processed %d", len(pending))
    return len(pending)


def process_reminder_24h() -> int:
    orders = db.find_orders_for_reminder("24h")
    for order in orders:
        try:
            notifier.send_reminder(order, "24h")
        except Exception:
            log.exception("reminder_24h failed for order %s", order["id"])
    if orders:
        log.info("reminder_24h: processed %d", len(orders))
    return len(orders)


def process_reminder_2h() -> int:
    orders = db.find_orders_for_reminder("2h")
    for order in orders:
        try:
            notifier.send_reminder(order, "2h")
        except Exception:
            log.exception("reminder_2h failed for order %s", order["id"])
    if orders:
        log.info("reminder_2h: processed %d", len(orders))
    return len(orders)