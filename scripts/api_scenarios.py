"""Acceptance scenarios for the four ACs, runnable without a network listener.

Run from the repository root:

    python scripts/api_scenarios.py

The script prints real HTTP status codes and error codes produced by the
FastAPI application through Starlette TestClient. No external service is used.
"""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["CRM_AUTO_CREATE"] = "0"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from crm.db import Base, get_db
from crm.main import app
from crm.models import Company
from crm.validation.industry import category_count, major_count

VALID_USCC = "91350100M000100Y43"


def main() -> int:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            run(client, session_factory)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
    return 0


def run(client: TestClient, session_factory) -> None:
    print("AC2 name normalization")
    created = client.post(
        "/api/crm/companies",
        json={
            "name": "  ＡＢＣ  （北京）  科技  ",
            "uscc": " 91350100m000100y43 ",
            "industry_code": "i65",
        },
    )
    body = created.json()
    print(f"  create normalized  status={created.status_code} name={body['name']!r}")
    too_short = client.post(
        "/api/crm/companies",
        json={"name": " A ", "uscc": VALID_USCC, "industry_code": "I"},
    )
    print(
        f"  short name         status={too_short.status_code} code={too_short.json()['code']}"
    )

    print("AC1 USCC validation")
    invalid_uscc = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100Y44", "industry_code": "I"},
    )
    print(
        f"  wrong check digit  status={invalid_uscc.status_code} code={invalid_uscc.json()['code']}"
    )
    illegal_letter = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100I43", "industry_code": "I"},
    )
    print(
        f"  letter I           status={illegal_letter.status_code} code={illegal_letter.json()['code']}"
    )
    print(f"  accepted code      {VALID_USCC}")

    print("Industry dictionary")
    invalid_industry = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": VALID_USCC, "industry_code": "99"},
    )
    print(
        f"  categories={category_count()} majors={major_count()} "
        f"invalid_status={invalid_industry.status_code} code={invalid_industry.json()['code']}"
    )

    print("AC3 lifecycle transitions")
    company_id = body["id"]
    illegal = client.post(
        f"/api/crm/companies/{company_id}/lifecycle",
        json={"to_status": "active"},
    )
    details = illegal.json()["details"]
    print(
        f"  prospect->active   status={illegal.status_code} code={illegal.json()['code']} "
        f"allowed={details['allowed']}"
    )
    set_status(session_factory, company_id, "active")
    legal = client.post(
        f"/api/crm/companies/{company_id}/lifecycle",
        json={"to_status": "churned", "reason": "合同到期不再续约"},
    )
    legal_body = legal.json()
    print(
        f"  active->churned    status={legal.status_code} new_status={legal_body['status']} "
        f"lifecycle_changed_at={'set' if legal_body['lifecycle_changed_at'] else 'missing'}"
    )

    print("AC4 reason policy")
    second = client.post(
        "/api/crm/companies",
        json={"name": "第二示例企业", "uscc": "91330106MA2K00001K", "industry_code": "I65"},
    ).json()
    set_status(session_factory, second["id"], "active")
    missing_reason = client.post(
        f"/api/crm/companies/{second['id']}/lifecycle",
        json={"to_status": "churned"},
    )
    print(
        f"  churned no reason  status={missing_reason.status_code} "
        f"code={missing_reason.json()['code']}"
    )


def set_status(session_factory, company_id: str, status: str) -> None:
    with session_factory() as session:
        company = session.get(Company, uuid.UUID(company_id))
        assert company is not None
        company.status = status
        session.commit()


if __name__ == "__main__":
    raise SystemExit(main())
