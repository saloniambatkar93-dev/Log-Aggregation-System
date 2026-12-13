"""FastAPI application entry point.  Run:  uvicorn app.main:app --reload  (from /backend)"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .alerts import ensure_default_rules
from .api.routes import public_router, router
from .config import get_settings
from .database import get_session_factory, init_db
from .services import demo_service, log_service, settings_service
from .services.realtime import manager

logging.basicConfig(level=get_settings().log_level,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("lagg")


async def retention_loop():
    """Hourly clean-up of logs older than the configured retention period."""
    Session = get_session_factory()
    while True:
        await asyncio.sleep(3600)
        try:
            with Session() as db:
                days = settings_service.get_int(db, "retention_days")
                deleted = log_service.purge_old_logs(db, days)
                if deleted:
                    logger.info("retention: deleted %s logs older than %s days", deleted, days)
        except Exception:
            logger.exception("retention job failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    manager.bind_loop(asyncio.get_running_loop())
    init_db()
    Session = get_session_factory()
    with Session() as db:
        ensure_default_rules(db)
        if cfg.demo_mode:
            n = demo_service.seed_if_empty(db, cfg.demo_seed_count)
            if n:
                logger.info("demo mode: seeded %s sample logs", n)
    tasks = [asyncio.create_task(retention_loop())]
    if cfg.demo_mode and cfg.demo_live:
        tasks.append(asyncio.create_task(demo_service.simulator_loop()))
        logger.info("demo mode: live log simulator started")
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="Log Aggregation System", version="1.0.0", lifespan=lifespan,
              description="Centralized log collection, monitoring, analysis and alerting.")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(public_router)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Validation error",
                                                  "errors": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]})


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    # Log the real error for operators, return a generic message to the client.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
