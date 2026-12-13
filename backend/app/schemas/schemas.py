"""Pydantic models = the shape of data going in and out of the API (also gives input validation)."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..processors.parser import LEVELS


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    timestamp: datetime
    received_at: datetime
    level: str
    service: str
    message: str
    source: Optional[str] = None
    fingerprint: str
    fields: Optional[Dict[str, Any]] = None
    raw: Optional[str] = None


class LogPage(BaseModel):
    items: List[LogOut]
    total: int
    page: int
    page_size: int
    pages: int


class IngestResult(BaseModel):
    accepted: int
    rejected: int
    errors: List[Dict[str, Any]] = []
    alerts_created: int = 0


class AlertRuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(pattern="^(level|threshold|repeated)$")
    level: str = "ERROR"
    service: Optional[str] = Field(default=None, max_length=100)
    threshold: int = Field(default=1, ge=1, le=100000)
    window_seconds: int = Field(default=300, ge=10, le=86400)
    severity: str = "ERROR"
    enabled: bool = True

    @field_validator("level", "severity")
    @classmethod
    def _level_ok(cls, v: str) -> str:
        v = v.upper()
        if v not in LEVELS:
            raise ValueError(f"must be one of {LEVELS}")
        return v


class AlertRuleOut(AlertRuleIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    rule_id: Optional[int]
    rule_name: Optional[str]
    severity: str
    service: Optional[str]
    title: str
    message: Optional[str]
    fingerprint: Optional[str]
    status: str
    count: int
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]
    log_id: Optional[int]


class SettingsIn(BaseModel):
    retention_days: Optional[int] = Field(default=None, ge=1, le=3650)
    stale_minutes: Optional[int] = Field(default=None, ge=1, le=1440)
    error_alert_threshold: Optional[int] = Field(default=None, ge=1, le=100000)
    error_alert_window_seconds: Optional[int] = Field(default=None, ge=10, le=86400)
    repeated_alert_threshold: Optional[int] = Field(default=None, ge=2, le=100000)
