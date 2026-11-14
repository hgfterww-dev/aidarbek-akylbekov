from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import errors
from app.api import (
    activity,
    admin,
    assets,
    auth,
    catalog,
    estimates,
    health,
    lifecycle,
    maintenance,
    materials,
    notes,
    organizations,
    reports,
    requests,
)
from app.config import settings
from app.log import BodyLimitMiddleware, RequestIdMiddleware, setup_logging

setup_logging(settings.log_level)

app = FastAPI(
    title="FixFlow API", version="1.0.0", openapi_url="/api/v1/openapi.json", docs_url="/api/v1/docs"
)
app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "Idempotency-Key", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Idempotent-Replay", "Retry-After"],
)
app.add_middleware(RequestIdMiddleware)
errors.install(app)

api = APIRouter(prefix="/api/v1")
for module in (
    health,
    auth,
    organizations,
    catalog,
    requests,
    lifecycle,
    estimates,
    materials,
    maintenance,
    notes,
    activity,
    reports,
    admin,
    assets,
):
    api.include_router(module.router)
api.include_router(lifecycle.schedule_router)
app.include_router(api)
