"""Runtime configuration. Every value comes from environment variables."""

from __future__ import annotations

import os

DEFAULT_DATABASE_URL = "sqlite+pysqlite:///./crm_dev.db"


def database_url() -> str:
    """Return the SQLAlchemy database URL (PostgreSQL in production)."""
    return os.environ.get("CRM_DATABASE_URL", DEFAULT_DATABASE_URL)


def auto_create_enabled() -> bool:
    """Local development convenience switch; production uses Alembic."""
    raw = os.environ.get("CRM_AUTO_CREATE", "1")
    return raw.strip().lower() not in {"0", "false", "no"}
