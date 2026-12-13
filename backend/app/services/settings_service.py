"""Runtime settings stored in the database (changeable from the Settings page)."""
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Setting


def defaults() -> dict:
    s = get_settings()
    return {
        "retention_days": s.retention_days,
        "stale_minutes": s.stale_minutes,
        "error_alert_threshold": 10,
        "error_alert_window_seconds": 300,
        "repeated_alert_threshold": 5,
    }


def get_all(db: Session) -> dict:
    values = defaults()
    for row in db.query(Setting).all():
        if row.key in values:
            values[row.key] = int(row.value)
    return values


def get_int(db: Session, key: str) -> int:
    return get_all(db)[key]


def update(db: Session, changes: dict) -> dict:
    for key, value in changes.items():
        if key not in defaults() or value is None:
            continue
        row = db.get(Setting, key)
        if row:
            row.value = str(value)
        else:
            db.add(Setting(key=key, value=str(value)))
    db.commit()
    return get_all(db)
