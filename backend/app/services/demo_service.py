"""Demo mode helpers: seed the database and (optionally) keep producing live logs."""
import asyncio
import logging
import random
from datetime import timedelta

from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_session_factory
from ..models import Alert, Log
from ..models.entities import utcnow
from ..processors.parser import parse_entry
from . import demo_data, log_service
from .realtime import manager

logger = logging.getLogger("lagg.demo")


def seed_if_empty(db: Session, count: int) -> int:
    """Insert `count` historical logs + some historical alerts (only when the DB has no logs)."""
    if db.query(Log).count() > 0:
        return 0
    rows = []
    for entry in demo_data.generate(count):
        n = parse_entry(entry)
        rows.append(Log(timestamp=n.timestamp, level=n.level, service=n.service, message=n.message,
                        source=n.source, fingerprint=n.fingerprint, fields=n.fields, raw=n.raw))
    db.add_all(rows)
    db.commit()

    # Historical alerts built from the most recent CRITICAL/ERROR logs (older ones are 'resolved').
    seen, now = set(), utcnow()
    crit = db.query(Log).filter(Log.level.in_(["CRITICAL", "ERROR"])).order_by(Log.timestamp.desc()).limit(300).all()
    made = 0
    for log in crit:
        key = (log.service, log.fingerprint)
        if key in seen or (log.level == "ERROR" and made > 20):
            continue
        seen.add(key)
        old = (now - log.timestamp) > timedelta(hours=2)
        db.add(Alert(rule_name="Critical event" if log.level == "CRITICAL" else "Error logged",
                     severity=log.level, service=log.service, title=f"{log.level} in {log.service}",
                     message=log.message[:160], fingerprint=log.fingerprint, count=1,
                     status="resolved" if old else "active", created_at=log.timestamp,
                     updated_at=log.timestamp, resolved_at=log.timestamp + timedelta(minutes=15) if old else None,
                     log_id=log.id))
        made += 1
        if made >= 30:
            break
    db.commit()
    return len(rows)


async def simulator_loop():
    """Every second or so, create a few new logs as if real apps were running."""
    rng = random.Random()
    Session = get_session_factory()
    incident = {"service": None, "left": 0}
    while True:
        try:
            await asyncio.sleep(rng.uniform(0.7, 1.6))
            entries = []
            now = utcnow()
            # occasionally start a small incident (an error burst in one service)
            if incident["left"] <= 0 and rng.random() < 0.015:
                incident = {"service": rng.choice(list(demo_data.SERVICES)), "left": rng.randint(8, 16)}
            for _ in range(rng.randint(1, 4)):
                if incident["left"] > 0 and rng.random() < 0.7:
                    incident["left"] -= 1
                    entries.append(demo_data.make_entry(rng, now, incident["service"],
                                                        rng.choices(["ERROR", "CRITICAL"], [9, 1])[0]))
                else:
                    entries.append(demo_data.make_entry(rng, now))

            def work():
                with Session() as db:
                    return log_service.ingest(db, entries, source="demo-simulator")

            result = await asyncio.to_thread(work)
            from ..api.routes import log_to_dict, alert_to_dict
            for log in result["stored"]:
                await manager.broadcast({"type": "log", "data": log_to_dict(log)})
            for alert in result["alerts"]:
                await manager.broadcast({"type": "alert", "data": alert_to_dict(alert)})
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("demo simulator error")
            await asyncio.sleep(3)
