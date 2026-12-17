"""
База данных галереи. SQLite, отдельная от всего остального.

Создаёт:
  - vorota.db          (рядом с этим файлом)
  - таблицу gallery_items
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "vorota.db"
GALLERY_DIR = Path(__file__).parent / "media" / "gallery"
GALLERY_DIR.mkdir(parents=True, exist_ok=True)


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Создаёт таблицу, если её нет."""
    conn = _conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gallery_items (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            url         TEXT    NOT NULL,
            alt         TEXT    NOT NULL DEFAULT '',
            sort_order  INTEGER NOT NULL DEFAULT 0,
            is_visible  INTEGER NOT NULL DEFAULT 1,
            created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def list_gallery() -> list[dict]:
    """Все видимые фото, новые сверху."""
    conn = _conn()
    rows = conn.execute(
        "SELECT id, url, alt FROM gallery_items "
        "WHERE is_visible = 1 "
        "ORDER BY sort_order ASC, id DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_gallery(url: str, alt: str = "") -> dict:
    """Добавляет фото, возвращает запись."""
    conn = _conn()
    cur = conn.execute(
        "INSERT INTO gallery_items (url, alt) VALUES (?, ?)",
        (url, alt or "")
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"id": new_id, "url": url, "alt": alt or ""}


def delete_gallery(item_id: int) -> str | None:
    """Удаляет фото. Возвращает URL (чтобы удалить файл) или None."""
    conn = _conn()
    row = conn.execute(
        "SELECT url FROM gallery_items WHERE id = ?", (item_id,)
    ).fetchone()
    if not row:
        conn.close()
        return None
    conn.execute("DELETE FROM gallery_items WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return row["url"]