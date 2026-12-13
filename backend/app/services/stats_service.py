"""Dashboard statistics. Time bucketing is done in Python so it works on SQLite and PostgreSQL alike."""
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Dict, List

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from ..models import Alert, Log
from ..models.entities import utcnow
from ..processors.parser import LEVELS
from . import settings_service

MAX_ROWS = 300_000  # safety cap for time-series scans


def overview(db: Session) -> Dict:
    rows = db.query(Log.level, func.count(Log.id)).group_by(Log.level).all()
    by_level = {lvl: 0 for lvl in LEVELS}
    by_level.update({lvl: n for lvl, n in rows})
    since = utcnow() - timedelta(hours=1)
    last_hour = db.query(func.count(Log.id)).filter(Log.timestamp >= since).scalar() or 0
    last_hour_err = db.query(func.count(Log.id)).filter(
        Log.timestamp >= since, Log.level.in_(["ERROR", "CRITICAL"])).scalar() or 0
    active_alerts = db.query(func.count(Alert.id)).filter(Alert.status.in_(["active", "acknowledged"])).scalar() or 0
    services = db.query(func.count(func.distinct(Log.service))).scalar() or 0
    return {
        "total": sum(by_level.values()),
        "by_level": by_level,
        "errors": by_level["ERROR"], "warnings": by_level["WARNING"], "critical": by_level["CRITICAL"],
        "last_hour": last_hour, "last_hour_errors": last_hour_err,
        "active_alerts": active_alerts, "services": services,
    }


def timeseries(db: Session, hours: float = 24, bucket_minutes: int = 60, service: str = None) -> List[Dict]:
    """Counts per time bucket, split by level. Empty buckets are included so charts have no gaps."""
    now = utcnow()
    step = timedelta(minutes=bucket_minutes)
    start = now - timedelta(hours=hours)
    # align the first bucket to the bucket size
    epoch = datetime(1970, 1, 1)
    start = epoch + ((start - epoch) // step) * step
    q = db.query(Log.timestamp, Log.level).filter(Log.timestamp >= start)
    if service:
        q = q.filter(Log.service == service)
    buckets: Dict[datetime, Counter] = defaultdict(Counter)
    for ts, level in q.limit(MAX_ROWS):
        b = epoch + ((ts - epoch) // step) * step
        buckets[b][level] += 1
    out, cur = [], start
    while cur <= now:
        c = buckets.get(cur, Counter())
        out.append({"time": cur.isoformat() + "Z", "total": sum(c.values()),
                    **{lvl: c.get(lvl, 0) for lvl in LEVELS}})
        cur += step
    return out


def service_stats(db: Session) -> List[Dict]:
    stale = settings_service.get_int(db, "stale_minutes")
    now = utcnow()
    recent_cut = now - timedelta(minutes=15)

    totals = db.query(
        Log.service,
        func.count(Log.id),
        func.sum(case((Log.level == "ERROR", 1), else_=0)),
        func.sum(case((Log.level == "WARNING", 1), else_=0)),
        func.sum(case((Log.level == "CRITICAL", 1), else_=0)),
        func.max(Log.timestamp),
    ).group_by(Log.service).all()

    recent = {s: (int(t or 0), int(e or 0), int(c or 0)) for s, t, e, c in db.query(
        Log.service, func.count(Log.id),
        func.sum(case((Log.level == "ERROR", 1), else_=0)),
        func.sum(case((Log.level == "CRITICAL", 1), else_=0)),
    ).filter(Log.timestamp >= recent_cut).group_by(Log.service).all()}

    out = []
    for service, total, err, warn, crit, last in totals:
        r_total, r_err, r_crit = recent.get(service, (0, 0, 0))
        if last is None or (now - last) > timedelta(minutes=stale):
            health = "silent"
        elif r_crit > 0 or (r_total >= 5 and r_err / r_total > 0.25):
            health = "critical"
        elif r_total >= 5 and r_err / r_total > 0.10:
            health = "degraded"
        else:
            health = "healthy"
        out.append({
            "service": service, "total": int(total), "errors": int(err or 0), "warnings": int(warn or 0),
            "critical": int(crit or 0), "last_seen": last.isoformat() + "Z" if last else None,
            "recent_total": r_total, "recent_errors": r_err, "health": health,
        })
    out.sort(key=lambda s: s["total"], reverse=True)
    return out


def top_errors(db: Session, limit: int = 10, hours: float = None) -> List[Dict]:
    q = db.query(
        Log.fingerprint, func.count(Log.id), func.max(Log.timestamp),
        func.min(Log.message), func.min(Log.service), func.min(Log.level),
    ).filter(Log.level.in_(["ERROR", "CRITICAL"]))
    if hours:
        q = q.filter(Log.timestamp >= utcnow() - timedelta(hours=hours))
    rows = q.group_by(Log.fingerprint).order_by(func.count(Log.id).desc()).limit(limit).all()
    return [{"fingerprint": f, "count": n, "last_seen": last.isoformat() + "Z",
             "message": msg, "service": svc, "level": lvl} for f, n, last, msg, svc, lvl in rows]


def error_distribution(db: Session) -> Dict:
    by_service = db.query(Log.service, func.count(Log.id)).filter(
        Log.level.in_(["ERROR", "CRITICAL"])).group_by(Log.service).order_by(func.count(Log.id).desc()).all()
    return {"by_service": [{"service": s, "count": n} for s, n in by_service]}


def volume_anomalies(db: Session, bucket_minutes: int = 5, lookback_hours: int = 6,
                     z_threshold: float = 3.0, min_count: int = 10) -> Dict:
    """Simple anomaly detection: compare each recent bucket with the average of the earlier buckets.
    z-score = (value - mean) / standard deviation. A high z-score means 'unusually many logs'."""
    series = timeseries(db, hours=lookback_hours, bucket_minutes=bucket_minutes)
    counts = [b["total"] for b in series]
    if len(counts) < 6:
        return {"bucket_minutes": bucket_minutes, "baseline_mean": 0, "baseline_std": 0, "anomalies": []}
    baseline = counts[:-3]               # everything except the last 3 buckets
    mean = statistics.fmean(baseline)
    std = statistics.pstdev(baseline) or 1.0
    anomalies = []
    for bucket in series[-3:]:
        z = (bucket["total"] - mean) / std
        if z >= z_threshold and bucket["total"] >= min_count:
            anomalies.append({"time": bucket["time"], "count": bucket["total"], "z_score": round(z, 2)})
    return {"bucket_minutes": bucket_minutes, "baseline_mean": round(mean, 2),
            "baseline_std": round(std, 2), "anomalies": anomalies}
