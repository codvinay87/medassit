from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import internal as internal_api
from app.api.v1 import (
    admin,
    alerts,
    ambulance,
    auth,
    calls,
    checkins,
    deliveries,
    feed,
    me,
    orders,
    search,
    shop,
    store,
    stream,
    tickets,
)
from app.jobs.scheduler_env import assert_no_skip_lock_outside_pytest
from app.jobs.scheduler import shutdown_scheduler, start_scheduler
from app.webhooks import n8n as n8n_webhook
from app.webhooks import orders as orders_webhook
from app.config import get_settings
from app.core.logging import configure_logging, request_id_ctx
from app.shared.ai.factory import validate_ai_providers
from app.db import SessionLocal, check_db
from app.services.ambulance import recover_stale_en_route_ambulances
from app.shared.errors import AppError, error_response

configure_logging()
settings = get_settings()
validate_ai_providers(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    assert_no_skip_lock_outside_pytest()
    db = SessionLocal()
    try:
        recovered = recover_stale_en_route_ambulances(db)
        if recovered:
            db.commit()
        else:
            db.rollback()
    finally:
        db.close()
    start_scheduler()
    yield
    shutdown_scheduler()


app = FastAPI(title="MedAssist API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    incoming = request.headers.get("X-Request-ID")
    request_id = incoming if incoming else uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    token = request_id_ctx.set(request_id)
    try:
        response = await call_next(request)
    finally:
        request_id_ctx.reset(token)
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return error_response(request, exc.code, exc.message, exc.status_code)


@app.get("/healthz")
def healthz():
    try:
        check_db()
        return {"status": "ok", "db": "ok"}
    except Exception:
        return {"status": "degraded", "db": "error"}


api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(me.router)
api_v1.include_router(alerts.router)
api_v1.include_router(stream.router)
api_v1.include_router(search.router)
api_v1.include_router(orders.router)
api_v1.include_router(tickets.router)
api_v1.include_router(calls.router)
api_v1.include_router(checkins.router)
api_v1.include_router(ambulance.router)
api_v1.include_router(shop.router)
api_v1.include_router(feed.router)
api_v1.include_router(deliveries.router)
api_v1.include_router(store.router)
api_v1.include_router(admin.router)
app.include_router(api_v1)
app.include_router(internal_api.router)
app.include_router(orders_webhook.router)
app.include_router(n8n_webhook.router)