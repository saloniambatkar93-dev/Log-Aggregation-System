"""Database tables."""
from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Index, Integer, String, Text

from ..database import Base


def utcnow() -> datetime:
    """Naive UTC datetime. We store every timestamp as naive UTC for SQLite/PostgreSQL parity."""
    return datetime.utcnow()


class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)       # when the event happened
    received_at = Column(DateTime, nullable=False, default=utcnow)  # when we stored it
    level = Column(String(10), nullable=False, index=True)
    service = Column(String(100), nullable=False, index=True)
    message = Column(Text, nullable=False)
    source = Column(String(100), nullable=True)                     # host / IP / ingest channel
    fingerprint = Column(String(40), nullable=False, index=True)    # groups "the same" error together
    fields = Column(JSON, nullable=True)                            # extracted + extra structured data
    raw = Column(Text, nullable=True)                               # original entry as received

    __table_args__ = (
        Index("ix_logs_service_ts", "service", "timestamp"),
        Index("ix_logs_level_ts", "level", "timestamp"),
    )


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    kind = Column(String(20), nullable=False)            # level | threshold | repeated
    level = Column(String(10), nullable=False, default="ERROR")   # minimum level the rule looks at
    service = Column(String(100), nullable=True)         # None = all services
    threshold = Column(Integer, nullable=False, default=1)
    window_seconds = Column(Integer, nullable=False, default=300)
    severity = Column(String(10), nullable=False, default="ERROR")
    enabled = Column(Boolean, nullable=False, default=True)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True)
    rule_id = Column(Integer, nullable=True, index=True)
    rule_name = Column(String(120), nullable=True)
    severity = Column(String(10), nullable=False, index=True)
    service = Column(String(100), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=True)
    fingerprint = Column(String(40), nullable=True, index=True)
    status = Column(String(15), nullable=False, default="active", index=True)  # active | acknowledged | resolved
    count = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, nullable=False, default=utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=utcnow)
    resolved_at = Column(DateTime, nullable=True)
    log_id = Column(Integer, nullable=True)


class Setting(Base):
    __tablename__ = "settings"

    key = Column(String(60), primary_key=True)
    value = Column(String(500), nullable=False)
