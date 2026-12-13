"""Shared test setup: a fresh SQLite database per test run, demo mode OFF so tests control all data."""
import os
import sys
import tempfile
from pathlib import Path

# Environment must be set BEFORE the app is imported.
_tmp = tempfile.mkdtemp(prefix="lagg-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["API_KEY"] = "test-key"
os.environ["DEMO_MODE"] = "false"
os.environ["DEMO_LIVE"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.alerts import ensure_default_rules  # noqa: E402
from app.database import Base, get_engine, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402

HEADERS = {"X-API-Key": "test-key"}


@pytest.fixture()
def client():
    """TestClient with empty tables and the default alert rules."""
    with TestClient(app) as c:  # starts the app (creates tables)
        Base.metadata.drop_all(bind=get_engine())
        Base.metadata.create_all(bind=get_engine())
        with get_session_factory()() as db:
            ensure_default_rules(db)
        c.headers.update(HEADERS)
        yield c


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=get_engine())
    Base.metadata.create_all(bind=get_engine())
    with get_session_factory()() as session:
        ensure_default_rules(session)
        yield session
