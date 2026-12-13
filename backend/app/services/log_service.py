"""Ingestion, search, export and retention."""
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Query, Session

from ..alerts import evaluate_logs
from ..config import get_settings
from ..models import Log
from ..models.entities import utcnow
from ..processors.parser import LogParseError, NormalizedLog, parse_entry


def ingest(db: Session, entries: Iterable[Any], default_service: Optional[str] = None,
           source: Optional[str] = None) -> Dict[str, Any]:
    """Parse + store a batch. Bad entries are rejected one by one, good ones still saved."""
    cfg = get_settings()
    stored: List[Log] = []
    errors: List[Dict[str, Any]] = []
    for index, entry in enumerate(entries):
        try:
            n: NormalizedLog = parse_entry(entry, default_service, cfg.max_message_length, source)
        except LogParseError as exc:
            errors.append({"index": index, "error": str(exc)})
            continue
        stored.append(Log(timestamp=n.timestamp, level=n.level, service=n.service, message=n.message,
                          source=n.source, fingerprint=n.fingerprint, fields=n.fields, raw=n.raw))
    if stored:
        db.add_all(stored)
        db.commit()
    new_alerts = evaluate_logs(db, stored) if stored else []
    return {"stored": stored, "errors": errors, "alerts": new_alerts}


def _like_escape(text: str) -> str:
    return re.sub(r"([%_\\])", r"\\\1", text)


def _naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Query datetimes may carry a timezone (e.g. '...Z'); the DB stores naive UTC."""
    if dt is not None and dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def apply_filters(q: Query, search: Optional[str] = None, levels: Optional[List[str]] = None,
                  services: Optional[List[str]] = None, start: Optional[datetime] = None,
                  end: Optional[datetime] = None) -> Query:
    if search:
        pattern = f"%{_like_escape(search.strip())}%"
        q = q.filter(or_(Log.message.ilike(pattern, escape="\\"), Log.service.ilike(pattern, escape="\\")))
    if levels:
        q = q.filter(Log.level.in_([l.upper() for l in levels]))
    if services:
        q = q.filter(Log.service.in_(services))
    start, end = _naive_utc(start), _naive_utc(end)
    if start:
        q = q.filter(Log.timestamp >= start)
    if end:
        q = q.filter(Log.timestamp <= end)
    return q


def purge_old_logs(db: Session, retention_days: int) -> int:
    cutoff = utcnow() - timedelta(days=retention_days)
    deleted = db.query(Log).filter(Log.timestamp < cutoff).delete(synchronize_session=False)
    db.commit()
    return deleted
