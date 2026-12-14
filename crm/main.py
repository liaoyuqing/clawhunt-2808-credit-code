"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from crm import __version__
from crm.config import auto_create_enabled
from crm.db import init_db
from crm.errors import register_exception_handlers
from crm.routers.companies import router as companies_router
from crm.routers.crm_lifecycle import router as lifecycle_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    if auto_create_enabled():
        init_db()
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="CRM company validation service",
        version=__version__,
        description="企业名称/USCC 规范化校验与生命周期流转",
        lifespan=lifespan,
    )
    register_exception_handlers(application)
    application.include_router(companies_router)
    application.include_router(lifecycle_router)

    @application.get("/healthz", tags=["ops"])
    def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return application


app = create_app()
