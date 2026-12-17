"""Точка входа: polling Telegram + APScheduler."""
from __future__ import annotations

import logging
import time

from apscheduler.schedulers.background import BackgroundScheduler

from . import config, handlers, jobs, telegram

log = logging.getLogger("bot")


def poll_loop() -> None:
    offset: int | None = None
    log.info("Telegram polling started (username=@%s)", config.TELEGRAM_BOT_USERNAME or "?")
    while True:
        try:
            updates = telegram.get_updates(offset=offset, timeout=config.TELEGRAM_POLL_TIMEOUT)
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    handlers.handle_update(u)
                except Exception:
                    log.exception("Update failed: %s", u.get("update_id"))
        except Exception:
            log.exception("Poll loop error — retry in 5s")
            time.sleep(5)


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        jobs.process_order_paid,
        "interval",
        seconds=config.ORDER_PAID_POLL_SECONDS,
        id="order_paid",
        replace_existing=True,
    )
    scheduler.add_job(
        jobs.process_reminder_24h,
        "interval",
        minutes=config.REMINDER_POLL_MINUTES,
        id="reminder_24h",
        replace_existing=True,
    )
    scheduler.add_job(
        jobs.process_reminder_2h,
        "interval",
        minutes=config.REMINDER_POLL_MINUTES,
        id="reminder_2h",
        replace_existing=True,
    )
    scheduler.start()
    log.info(
        "Scheduler: order_paid=%ss reminder=%smin",
        config.ORDER_PAID_POLL_SECONDS,
        config.REMINDER_POLL_MINUTES,
    )
    return scheduler


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if not config.TELEGRAM_BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN не задан. Завершаю.")
        raise SystemExit(1)
    if not config.DATABASE_URL:
        log.error("DATABASE_URL не задан. Завершаю.")
        raise SystemExit(1)

    scheduler = start_scheduler()
    try:
        poll_loop()
    except KeyboardInterrupt:
        log.info("Shutting down…")
    finally:
        scheduler.shutdown(wait=False)