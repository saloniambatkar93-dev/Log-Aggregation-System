"""Alert engine.

Three kinds of rules:
  level      -> fire when a single log is at/above a level (e.g. every CRITICAL log)
  threshold  -> fire when N logs at/above a level arrive within a time window
  repeated   -> fire when the *same* error (same fingerprint) repeats N times in a window

To avoid alert floods, an open alert for the same rule + service (+ fingerprint)
is updated (count + 1) instead of creating a new alert every time.
"""
from datetime import timedelta
from typing import Iterable, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Alert, AlertRule, Log
from ..models.entities import utcnow
from ..processors.parser import LEVEL_RANK
from ..services import settings_service

OPEN = ("active", "acknowledged")


def ensure_default_rules(db: Session) -> None:
    """Create the built-in rules the first time the app starts."""
    if db.query(AlertRule).count() > 0:
        return
    cfg = settings_service.get_all(db)
    db.add_all([
        AlertRule(name="Critical event", kind="level", level="CRITICAL", severity="CRITICAL"),
        AlertRule(name="Error logged", kind="level", level="ERROR", severity="ERROR"),
        AlertRule(name="Error burst", kind="threshold", level="ERROR",
                  threshold=cfg["error_alert_threshold"], window_seconds=cfg["error_alert_window_seconds"],
                  severity="CRITICAL"),
        AlertRule(name="Repeated error", kind="repeated", level="ERROR",
                  threshold=cfg["repeated_alert_threshold"], window_seconds=cfg["error_alert_window_seconds"],
                  severity="WARNING"),
    ])
    db.commit()


def _upsert_alert(db: Session, rule: AlertRule, log: Log, title: str, message: str,
                  severity: str, fingerprint, created: List[Alert]) -> None:
    q = db.query(Alert).filter(Alert.rule_id == rule.id, Alert.status.in_(OPEN),
                               Alert.service == log.service)
    if fingerprint:
        q = q.filter(Alert.fingerprint == fingerprint)
    existing = q.order_by(Alert.id.desc()).first()
    now = utcnow()
    if existing and (now - existing.updated_at) < timedelta(seconds=max(rule.window_seconds, 60)):
        existing.count += 1
        existing.updated_at = now
        existing.message = message
        existing.log_id = log.id
        return
    alert = Alert(rule_id=rule.id, rule_name=rule.name, severity=severity, service=log.service,
                  title=title, message=message, fingerprint=fingerprint, status="active",
                  count=1, created_at=now, updated_at=now, log_id=log.id)
    db.add(alert)
    created.append(alert)


def evaluate_logs(db: Session, logs: Iterable[Log]) -> List[Alert]:
    """Check freshly stored logs against all enabled rules. Returns the NEW alerts."""
    rules = db.query(AlertRule).filter(AlertRule.enabled.is_(True)).all()
    created: List[Alert] = []
    if not rules:
        return created
    now = utcnow()
    for log in logs:
        rank = LEVEL_RANK[log.level]
        for rule in rules:
            if rule.service and rule.service != log.service:
                continue
            if rank < LEVEL_RANK[rule.level]:
                continue
            short = log.message if len(log.message) <= 160 else log.message[:157] + "..."
            if rule.kind == "level":
                _upsert_alert(db, rule, log, f"{log.level} in {log.service}", short,
                              log.level, log.fingerprint, created)
            elif rule.kind in ("threshold", "repeated"):
                since = now - timedelta(seconds=rule.window_seconds)
                q = db.query(func.count(Log.id)).filter(
                    Log.timestamp >= since, Log.level.in_(
                        [l for l, r in LEVEL_RANK.items() if r >= LEVEL_RANK[rule.level]]))
                if rule.service:
                    q = q.filter(Log.service == rule.service)
                if rule.kind == "threshold":
                    q = q.filter(Log.service == log.service)
                    n = q.scalar() or 0
                    if n >= rule.threshold:
                        _upsert_alert(db, rule, log, f"{n} errors in {rule.window_seconds // 60 or 1} min: {log.service}",
                                      f"{n} logs at {rule.level} or above in the last {rule.window_seconds}s",
                                      rule.severity, None, created)
                else:
                    n = q.filter(Log.fingerprint == log.fingerprint).scalar() or 0
                    if n >= rule.threshold:
                        _upsert_alert(db, rule, log, f"Repeated error in {log.service} ({n}x)",
                                      short, rule.severity, log.fingerprint, created)
            db.flush()
    db.commit()
    return created
