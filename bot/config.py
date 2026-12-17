import os
from dotenv import load_dotenv

load_dotenv()


def _clean_dsn(dsn: str) -> str:
    """Приводим DSN к формату psycopg3 ('postgresql://...')."""
    for prefix in ("postgresql+psycopg2://", "postgresql+psycopg://", "postgresql+asyncpg://"):
        if dsn.startswith(prefix):
            return "postgresql://" + dsn[len(prefix):]
    if dsn.startswith("postgres://"):
        return "postgresql://" + dsn[len("postgres://"):]
    return dsn


TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_BOT_USERNAME = os.getenv("TELEGRAM_BOT_USERNAME", "").strip()
DATABASE_URL = _clean_dsn(os.getenv("DATABASE_URL", "").strip())
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")

TELEGRAM_POLL_TIMEOUT = int(os.getenv("TELEGRAM_POLL_TIMEOUT", "25"))
ORDER_PAID_POLL_SECONDS = int(os.getenv("ORDER_PAID_POLL_SECONDS", "10"))
REMINDER_POLL_MINUTES = int(os.getenv("REMINDER_POLL_MINUTES", "5"))