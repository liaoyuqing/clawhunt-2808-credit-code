"""Shared pytest fixtures: an isolated in-memory database per test."""

from __future__ import annotations

import os
import uuid

os.environ["CRM_AUTO_CREATE"] = "0"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from crm.db import Base, get_db
from crm.main import app
from crm.models import Company

VALID_USCC = "91350100M000100Y43"


@pytest.fixture()
def engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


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
