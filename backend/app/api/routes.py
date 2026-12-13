"""All REST + WebSocket endpoints (prefix /api/v1)."""
import csv
import io
import json
import logging
import math
from datetime import datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..alerts.engine import OPEN
from ..config import get_settings
from ..database import get_db
from ..models import Alert, AlertRule, Log
from ..models.entities import utcnow
from ..processors.parser import LEVELS
from ..schemas import (AlertOut, AlertRuleIn, AlertRuleOut, IngestResult, LogOut, LogPage, SettingsIn)
from ..security import key_is_valid, require_api_key
from ..services import log_service, settings_service, stats_service
from ..services.realtime import manager

logger = logging.getLogger("lagg.api")
router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])
public_router = APIRouter()

MAX_BODY_BYTES = 5 * 1024 * 1024


def log_to_dict(log: Log) -> dict:
    return json.loads(LogOut.model_validate(log).model_dump_json(exclude={"raw"}))


def alert_to_dict(alert: Alert) -> dict:
    return json.loads(AlertOut.model_validate(alert).model_dump_json())


def _publish(result: dict):
    for log in result["stored"]:
        manager.broadcast_threadsafe({"type": "log", "data": log_to_dict(log)})
    for alert in result["alerts"]:
        manager.broadcast_threadsafe({"type": "alert", "data": alert_to_dict(alert)})


def _result(result: dict) -> IngestResult:
    return IngestResult(accepted=len(result["stored"]), rejected=len(result["errors"]),
                        errors=result["errors"][:50], alerts_created=len(result["alerts"]))


# ------------------------------------------------------------------ health
@public_router.get("/health", tags=["system"])
def health(db: Session = Depends(get_db)):
    db.query(Log.id).limit(1).all()  # proves the database is reachable
    return {"status": "ok", "time": utcnow().isoformat() + "Z", "demo_mode": get_settings().demo_mode}


# ------------------------------------------------------------------ ingestion
@router.post("/ingest", response_model=IngestResult, tags=["ingestion"], status_code=202)
async def ingest_json(request: Request, service: Optional[str] = None, db: Session = Depends(get_db)):
    """Send one log object, a list of log objects, or {"logs": [...]}. Strings (plain text lines) also work."""
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(413, "Request body too large (max 5 MB)")
    try:
        data: Any = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "Body is not valid JSON. For plain text use POST /api/v1/ingest/text")
    if isinstance(data, dict) and isinstance(data.get("logs"), list):
        entries = data["logs"]
        service = service or data.get("service")
    elif isinstance(data, list):
        entries = data
    else:
        entries = [data]
    if not entries:
        raise HTTPException(422, "No log entries supplied")
    if len(entries) > get_settings().max_batch_size:
        raise HTTPException(413, f"Too many entries (max {get_settings().max_batch_size} per request)")
    client = request.client.host if request.client else None
    result = log_service.ingest(db, entries, default_service=service, source=client)
    _publish(result)
    if not result["stored"]:
        raise HTTPException(422, {"message": "All entries were rejected", "errors": result["errors"][:50]})
    return _result(result)


@router.post("/ingest/text", response_model=IngestResult, tags=["ingestion"], status_code=202)
async def ingest_text(request: Request, service: str = Query(..., min_length=1, max_length=100),
                      db: Session = Depends(get_db)):
    """Plain-text logs, one entry per line (Content-Type: text/plain)."""
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(413, "Request body too large (max 5 MB)")
    lines = [l for l in body.decode("utf-8", errors="replace").splitlines() if l.strip()]
    if not lines:
        raise HTTPException(422, "Body is empty")
    if len(lines) > get_settings().max_batch_size:
        raise HTTPException(413, f"Too many lines (max {get_settings().max_batch_size} per request)")
    client = request.client.host if request.client else None
    result = log_service.ingest(db, lines, default_service=service, source=client)
    _publish(result)
    if not result["stored"]:
        raise HTTPException(422, {"message": "All lines were rejected", "errors": result["errors"][:50]})
    return _result(result)


# ------------------------------------------------------------------ search
def _filters(q, search, level, service, start, end):
    return log_service.apply_filters(q, search, level, service, start, end)


@router.get("/logs", response_model=LogPage, tags=["logs"])
def list_logs(search: Optional[str] = Query(None, max_length=200),
              level: Optional[List[str]] = Query(None), service: Optional[List[str]] = Query(None),
              start: Optional[datetime] = None, end: Optional[datetime] = None,
              page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500),
              order: str = Query("desc", pattern="^(asc|desc)$"), db: Session = Depends(get_db)):
    bad = [l for l in (level or []) if l.upper() not in LEVELS]
    if bad:
        raise HTTPException(422, f"Unknown level(s): {bad}. Use {LEVELS}")
    q = _filters(db.query(Log), search, level, service, start, end)
    total = q.count()
    ordering = Log.timestamp.desc() if order == "desc" else Log.timestamp.asc()
    items = q.order_by(ordering, Log.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return LogPage(items=items, total=total, page=page, page_size=page_size,
                   pages=max(1, math.ceil(total / page_size)))


@router.get("/logs/export", tags=["logs"])
def export_logs(format: str = Query("csv", pattern="^(csv|json)$"), search: Optional[str] = None,
                level: Optional[List[str]] = Query(None), service: Optional[List[str]] = Query(None),
                start: Optional[datetime] = None, end: Optional[datetime] = None,
                limit: int = Query(10000, ge=1, le=100000), db: Session = Depends(get_db)):
    rows = _filters(db.query(Log), search, level, service, start, end).order_by(Log.timestamp.desc()).limit(limit).all()
    stamp = utcnow().strftime("%Y%m%d-%H%M%S")
    if format == "json":
        payload = json.dumps([log_to_dict(r) for r in rows], indent=2)
        return StreamingResponse(iter([payload]), media_type="application/json",
                                 headers={"Content-Disposition": f'attachment; filename="logs-{stamp}.json"'})
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "timestamp", "level", "service", "source", "message"])
    for r in rows:
        # prefix risky cells so spreadsheets do not run them as formulas (CSV injection protection)
        msg = r.message if not r.message.startswith(("=", "+", "-", "@")) else "'" + r.message
        writer.writerow([r.id, r.timestamp.isoformat(), r.level, r.service, r.source or "", msg])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="logs-{stamp}.csv"'})


@router.get("/logs/{log_id}", response_model=LogOut, tags=["logs"])
def get_log(log_id: int, db: Session = Depends(get_db)):
    log = db.get(Log, log_id)
    if not log:
        raise HTTPException(404, "Log not found")
    return log


@router.get("/services/names", tags=["logs"])
def service_names(db: Session = Depends(get_db)):
    return [s for (s,) in db.query(Log.service).distinct().order_by(Log.service).all()]


# ------------------------------------------------------------------ stats
@router.get("/stats/overview", tags=["analytics"])
def stats_overview(db: Session = Depends(get_db)):
    return stats_service.overview(db)


@router.get("/stats/timeseries", tags=["analytics"])
def stats_timeseries(hours: float = Query(24, gt=0, le=720), bucket_minutes: int = Query(60, ge=1, le=1440),
                     service: Optional[str] = None, db: Session = Depends(get_db)):
    if hours * 60 / bucket_minutes > 2000:
        raise HTTPException(422, "Too many buckets; use a larger bucket_minutes")
    return stats_service.timeseries(db, hours, bucket_minutes, service)


@router.get("/stats/services", tags=["analytics"])
def stats_services(db: Session = Depends(get_db)):
    return stats_service.service_stats(db)


@router.get("/stats/top-errors", tags=["analytics"])
def stats_top_errors(limit: int = Query(10, ge=1, le=50), hours: Optional[float] = Query(None, gt=0),
                     db: Session = Depends(get_db)):
    return stats_service.top_errors(db, limit, hours)


@router.get("/stats/error-distribution", tags=["analytics"])
def stats_error_distribution(db: Session = Depends(get_db)):
    return stats_service.error_distribution(db)


@router.get("/stats/anomalies", tags=["analytics"])
def stats_anomalies(bucket_minutes: int = Query(5, ge=1, le=60), db: Session = Depends(get_db)):
    return stats_service.volume_anomalies(db, bucket_minutes=bucket_minutes)


# ------------------------------------------------------------------ alerts
@router.get("/alerts", tags=["alerts"])
def list_alerts(status: Optional[str] = Query(None, pattern="^(active|acknowledged|resolved|open)$"),
                severity: Optional[str] = None, page: int = Query(1, ge=1),
                page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    q = db.query(Alert)
    if status == "open":
        q = q.filter(Alert.status.in_(OPEN))
    elif status:
        q = q.filter(Alert.status == status)
    if severity:
        q = q.filter(Alert.severity == severity.upper())
    total = q.count()
    items = q.order_by(Alert.updated_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [AlertOut.model_validate(a) for a in items], "total": total, "page": page,
            "page_size": page_size}


def _get_alert(db: Session, alert_id: int) -> Alert:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(404, "Alert not found")
    return alert


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut, tags=["alerts"])
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = _get_alert(db, alert_id)
    if alert.status == "active":
        alert.status = "acknowledged"
        alert.updated_at = utcnow()
        db.commit()
    return alert


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut, tags=["alerts"])
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = _get_alert(db, alert_id)
    if alert.status != "resolved":
        alert.status = "resolved"
        alert.resolved_at = alert.updated_at = utcnow()
        db.commit()
    return alert


@router.get("/alert-rules", response_model=List[AlertRuleOut], tags=["alerts"])
def list_rules(db: Session = Depends(get_db)):
    return db.query(AlertRule).order_by(AlertRule.id).all()


@router.post("/alert-rules", response_model=AlertRuleOut, status_code=201, tags=["alerts"])
def create_rule(rule: AlertRuleIn, db: Session = Depends(get_db)):
    row = AlertRule(**rule.model_dump())
    db.add(row)
    db.commit()
    return row


@router.put("/alert-rules/{rule_id}", response_model=AlertRuleOut, tags=["alerts"])
def update_rule(rule_id: int, rule: AlertRuleIn, db: Session = Depends(get_db)):
    row = db.get(AlertRule, rule_id)
    if not row:
        raise HTTPException(404, "Rule not found")
    for k, v in rule.model_dump().items():
        setattr(row, k, v)
    db.commit()
    return row


@router.delete("/alert-rules/{rule_id}", status_code=204, tags=["alerts"])
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    row = db.get(AlertRule, rule_id)
    if not row:
        raise HTTPException(404, "Rule not found")
    db.delete(row)
    db.commit()


# ------------------------------------------------------------------ settings
@router.get("/settings", tags=["settings"])
def read_settings(db: Session = Depends(get_db)):
    cfg = get_settings()
    return {"values": settings_service.get_all(db),
            "info": {"demo_mode": cfg.demo_mode, "database": cfg.database_url.split(":")[0],
                     "max_batch_size": cfg.max_batch_size, "ingest_path": "/api/v1/ingest"}}


@router.put("/settings", tags=["settings"])
def write_settings(body: SettingsIn, db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_none=True)
    values = settings_service.update(db, changes)
    # keep the two built-in threshold rules in sync with the numbers on the Settings page
    burst = db.query(AlertRule).filter(AlertRule.name == "Error burst").first()
    repeated = db.query(AlertRule).filter(AlertRule.name == "Repeated error").first()
    if burst:
        burst.threshold, burst.window_seconds = values["error_alert_threshold"], values["error_alert_window_seconds"]
    if repeated:
        repeated.threshold, repeated.window_seconds = values["repeated_alert_threshold"], values["error_alert_window_seconds"]
    db.commit()
    return {"values": values}


@router.post("/settings/purge", tags=["settings"])
def purge_now(db: Session = Depends(get_db)):
    days = settings_service.get_int(db, "retention_days")
    return {"deleted": log_service.purge_old_logs(db, days), "retention_days": days}


# ------------------------------------------------------------------ websocket
@public_router.websocket("/ws/logs")
async def ws_logs(ws: WebSocket, api_key: Optional[str] = None):
    """Live stream of new logs and alerts. Connect with ws://host/ws/logs?api_key=KEY"""
    if not key_is_valid(api_key):
        await ws.close(code=4401)
        return
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()  # we ignore client messages; this just detects disconnects
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws)
