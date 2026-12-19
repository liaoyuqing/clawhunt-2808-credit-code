"""Shared pytest fixtures: every database test runs on a real PostgreSQL 16.

Set ``CRM_DATABASE_URL`` to a PostgreSQL 16 database before running pytest
(for example a dedicated schema on a PostgreSQL 16 test instance, selected with
``?options=-csearch_path%3Dyour_schema`` so it cannot clash with existing tables).
There is no SQLite fallback: the session fixture refuses any other backend and
applies ``alembic upgrade head`` before the first test.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

os.environ["CRM_AUTO_CREATE"] = "0"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from crm.db import get_db
from crm.main import app
from crm.models import Company

VALID_USCC = "91350100M000100Y43"
REPO_ROOT = Path(__file__).resolve().parents[1]


def _test_database_url() -> str:
    url = os.environ.get("CRM_DATABASE_URL", "").strip()
    if not url:
        pytest.exit(
            "CRM_DATABASE_URL is required: the test suite runs on PostgreSQL 16 only. "
            "Start the repository's PostgreSQL 16 container and export the URL from README.",
            returncode=1,
        )
    if not url.startswith("postgresql"):
        pytest.exit(
            "CRM_DATABASE_URL must point at PostgreSQL 16, got backend "
            + repr(url.split(":", 1)[0]),
            returncode=1,
        )
    return url


def _alembic_config(url: str) -> Config:
    config = Config()
    config.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session", autouse=True)
def pg_engine() -> Engine:
    """Connect to PostgreSQL 16, verify the server version, run migrations."""
    url = _test_database_url()
    os.environ["CRM_DATABASE_URL"] = url
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as connection:
        backend = connection.dialect.name
        server_version = connection.execute(text("SHOW server_version")).scalar_one()
        server_version_num = int(
            connection.execute(text("SHOW server_version_num")).scalar_one()
        )
    if backend != "postgresql" or not 160000 <= server_version_num < 170000:
        engine.dispose()
        pytest.exit(
            f"Tests require PostgreSQL 16, connected backend is {backend!r} "
            f"with server version {server_version!r}",
            returncode=1,
        )
    command.upgrade(_alembic_config(url), "head")
    yield engine
    engine.dispose()


@pytest.fixture()
def engine(pg_engine: Engine) -> Engine:
    """Give every test an empty companies table on the migrated PG16 database."""
    with pg_engine.begin() as connection:
        connection.execute(text("DELETE FROM companies"))
    yield pg_engine
    with pg_engine.begin() as connection:
        connection.execute(text("DELETE FROM companies"))


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def company_factory(client):
    def create(
        name: str = "示例企业",
        uscc: str = VALID_USCC,
        industry_code: str = "I65",
    ) -> dict:
        response = client.post(
            "/api/crm/companies",
            json={"name": name, "uscc": uscc, "industry_code": industry_code},
        )
        assert response.status_code == 201, response.text
        return response.json()

    return create


@pytest.fixture()
def set_status(session_factory):
    def _set(company_id: str, status: str) -> None:
        with session_factory() as session:
            company = session.get(Company, uuid.UUID(company_id))
            assert company is not None
            company.status = status
            session.commit()

    return _set
