from fastapi import APIRouter, FastAPI

from app import errors
from app.api import (
    auth,
    catalog,
    estimates,
    health,
    lifecycle,
    maintenance,
    materials,
    organizations,
    requests,
)
from app.config import settings
from app.log import RequestIdMiddleware, setup_logging

setup_logging(settings.log_level)

app = FastAPI(
    title="FixFlow API", version="1.0.0", openapi_url="/api/v1/openapi.json", docs_url="/api/v1/docs"
)
app.add_middleware(RequestIdMiddleware)
errors.install(app)

api = APIRouter(prefix="/api/v1")
for module in (health, auth, organizations, catalog, requests, lifecycle, estimates, materials, maintenance):
    api.include_router(module.router)
api.include_router(lifecycle.schedule_router)
app.include_router(api)
