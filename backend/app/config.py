"""Application configuration.

All settings come from environment variables (or a .env file) so that no
secret is ever hardcoded. See .env.example for the full list.
"""
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the project root (two levels above /backend/app) if it exists.
_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_key: str
    demo_mode: bool
    demo_live: bool
    demo_seed_count: int
    cors_origins: list
    retention_days: int
    stale_minutes: int
    max_batch_size: int
    max_message_length: int
    log_level: str


@lru_cache
def get_settings() -> Settings:
    default_db = f"sqlite:///{(_ROOT / 'database' / 'logs.db').as_posix()}"
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return Settings(
        database_url=os.getenv("DATABASE_URL", default_db),
        api_key=os.getenv("API_KEY", "demo-api-key-change-me"),
        demo_mode=_bool("DEMO_MODE", True),
        demo_live=_bool("DEMO_LIVE", True),
        demo_seed_count=int(os.getenv("DEMO_SEED_COUNT", "1500")),
        cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        retention_days=int(os.getenv("RETENTION_DAYS", "30")),
        stale_minutes=int(os.getenv("STALE_MINUTES", "10")),
        max_batch_size=int(os.getenv("MAX_BATCH_SIZE", "1000")),
        max_message_length=int(os.getenv("MAX_MESSAGE_LENGTH", "10000")),
        log_level=os.getenv("APP_LOG_LEVEL", "INFO").upper(),
    )
