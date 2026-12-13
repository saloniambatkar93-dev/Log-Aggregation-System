"""Direct database-level tests (no HTTP)."""
from app.models import Log
from app.services import log_service
from app.services.demo_service import seed_if_empty


def test_ingest_service_stores_normalized_rows(db):
    result = log_service.ingest(db, [{"message": "hi", "service": "A B", "level": "fatal"}, "garbage {"],
                                default_service="fallback")
    assert len(result["stored"]) == 2 and not result["errors"]
    rows = db.query(Log).order_by(Log.id).all()
    assert rows[0].service == "a-b" and rows[0].level == "CRITICAL"
    assert rows[1].service == "fallback"
    assert all(r.fingerprint and r.timestamp for r in rows)


def test_demo_seed_creates_over_1000_logs_and_is_idempotent(db):
    assert seed_if_empty(db, 1200) >= 1200
    assert db.query(Log).count() > 1000
    assert seed_if_empty(db, 1200) == 0
    levels = {l for (l,) in db.query(Log.level).distinct()}
    assert levels == {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    services = {s for (s,) in db.query(Log.service).distinct()}
    assert len(services) == 5
