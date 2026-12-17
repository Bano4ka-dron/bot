"""Доступ к общей БД. Минимальный набор запросов, без ORM."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row

from . import config


@contextmanager
def get_conn():
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


# ---------------------------------------------------------------
# Привязка / отвязка
# ---------------------------------------------------------------
def link_user(chat_id: str, token: str) -> dict | None:
    """
    Находит user по telegram_link_token. Проверяет TTL. Привязывает chat_id.
    Возвращает {id, email} или None.
    """
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, email, telegram_link_token_expires_at
            FROM users
            WHERE telegram_link_token = %s
            """,
            (token,),
        )
        row = cur.fetchone()
        if not row:
            return None

        expires = row["telegram_link_token_expires_at"]
        if expires and expires < datetime.now(timezone.utc):
            return None

        # один чат — один аккаунт: у прежнего владельца очищаем
        cur.execute(
            "UPDATE users SET telegram_chat_id = NULL WHERE telegram_chat_id = %s AND id != %s",
            (str(chat_id), row["id"]),
        )
        cur.execute(
            """
            UPDATE users
            SET telegram_chat_id = %s,
                telegram_link_token = NULL,
                telegram_link_token_expires_at = NULL,
                notify_telegram = TRUE
            WHERE id = %s
            """,
            (str(chat_id), row["id"]),
        )
        conn.commit()
        return {"id": row["id"], "email": row["email"]}


def unlink_user(chat_id: str) -> str | None:
    """Возвращает email отвязанного пользователя или None."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE users
            SET telegram_chat_id = NULL
            WHERE telegram_chat_id = %s
            RETURNING email
            """,
            (str(chat_id),),
        )
        row = cur.fetchone()
        conn.commit()
        return row["email"] if row else None


# ---------------------------------------------------------------
# Поиск работы
# ---------------------------------------------------------------
_ORDER_SELECT = """
    SELECT o.id, o.number, o.user_id, o.event_id,
           e.title, e.date_start, e.date_end, e.venue, e.address, e.slug,
           u.telegram_chat_id, u.notify_telegram
    FROM orders o
    JOIN users u  ON u.id = o.user_id
    JOIN events e ON e.id = o.event_id
"""


def find_pending_order_paid() -> list[dict]:
    """Оплаченные заказы, по которым ещё НЕ отправлено telegram-уведомление order_paid."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            _ORDER_SELECT
            + """
            WHERE o.status = 'paid'
              AND u.telegram_chat_id IS NOT NULL
              AND u.notify_telegram = TRUE
              AND NOT EXISTS (
                  SELECT 1 FROM notification_log nl
                  WHERE nl.channel = 'telegram'
                    AND nl.template = 'order_paid'
                    AND nl.order_id = o.id
                    AND nl.status = 'sent'
              )
            """
        )
        return cur.fetchall()


def find_orders_for_reminder(kind: str) -> list[dict]:
    """
    kind: '24h' | '2h'.
    Находит оплаченные заказы, у которых date_start попадает в окно:
      '24h' → [now+23h, now+25h]
      '2h'  → [now+1h,  now+3h]
    И по которым ещё нет telegram-напоминания этого вида.
    """
    template = f"reminder_{kind}"
    if kind == "24h":
        h_from, h_to = 23, 25
    elif kind == "2h":
        h_from, h_to = 1, 3
    else:
        raise ValueError(f"unknown reminder kind: {kind}")

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            _ORDER_SELECT
            + """
            WHERE o.status = 'paid'
              AND u.telegram_chat_id IS NOT NULL
              AND u.notify_telegram = TRUE
              AND e.date_start BETWEEN NOW() + make_interval(hours => %s)
                                   AND NOW() + make_interval(hours => %s)
              AND NOT EXISTS (
                  SELECT 1 FROM notification_log nl
                  WHERE nl.channel = 'telegram'
                    AND nl.template = %s
                    AND nl.order_id = o.id
                    AND nl.status = 'sent'
              )
            """,
            (h_from, h_to, template),
        )
        return cur.fetchall()


def get_order_tickets(order_id: int) -> list[dict]:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT t.id, t.code, t.holder_name,
                   tt.name AS ticket_type_name
            FROM tickets t
            LEFT JOIN ticket_types tt ON tt.id = t.ticket_type_id
            WHERE t.order_id = %s
              AND t.status = 'issued'
            ORDER BY t.id
            """,
            (order_id,),
        )
        return cur.fetchall()


def log_notification(
    recipient: str,
    template: str,
    order_id: int | None,
    ok: bool,
    error: str | None = None,
) -> None:
    """Пишем в общую таблицу notification_log — для аудита и дедупликации."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO notification_log
                (channel, recipient, template, order_id, status, error, created_at)
            VALUES ('telegram', %s, %s, %s, %s, %s, NOW())
            """,
            (recipient, template, order_id, "sent" if ok else "failed", error),
        )
        conn.commit()