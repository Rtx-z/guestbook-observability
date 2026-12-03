import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel
from typing import List, Optional

from app.config import settings
from app.db import check_db, close_pool, init_pool
from app.logging_config import configure_logging
from app.metrics import REQUEST_COUNT, REQUEST_DURATION

configure_logging(settings.log_level)
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    logger.info("app_started")
    yield
    await close_pool()
    logger.info("app_stopped")


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    endpoint = request.url.path
    if endpoint != "/metrics":
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=endpoint,
            status=str(response.status_code),
        ).inc()
        REQUEST_DURATION.labels(
            method=request.method, endpoint=endpoint
        ).observe(duration)

    logger.info(
        "request",
        method=request.method,
        path=endpoint,
        status_code=response.status_code,
        duration_ms=round(duration * 1000, 2),
    )
    return response


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    ok = await check_db()
    if not ok:
        return JSONResponse(
            status_code=503, content={"status": "not ready", "db": "down"}
        )
    return {"status": "ready", "db": "up"}


@app.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


class Alert(BaseModel):
    status: str
    labels: dict
    annotations: dict
    startsAt: str
    endsAt: Optional[str] = None
    generatorURL: Optional[str] = None


class AlertmanagerWebhook(BaseModel):
    version: str
    groupKey: str
    status: str
    receiver: str
    groupLabels: dict
    commonLabels: dict
    commonAnnotations: dict
    externalURL: str
    alerts: List[Alert]


@app.post("/alerts/webhook")
async def receive_alert(payload: AlertmanagerWebhook):
    logger.info(
        "alert_received",
        status=payload.status,
        alerts_count=len(payload.alerts),
        alert_names=[a.labels.get("alertname") for a in payload.alerts],
        summary=payload.commonAnnotations.get("summary", ""),
    )
    return {"status": "ok"}
