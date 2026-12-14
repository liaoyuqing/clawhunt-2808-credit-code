"""Create/update service paths must apply normalization and validation."""

from __future__ import annotations


def test_create_company_applies_all_normalizers(client) -> None:
    response = client.post(
        "/api/crm/companies",
        json={
            "name": "  ＡＢＣ  科技  ",
            "uscc": " 91350100m000100y43 ",
            "industry_code": "i65",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "ABC 科技"
    assert body["uscc"] == "91350100M000100Y43"
    assert body["industry_code"] == "I65"
    assert body["status"] == "prospect"
    assert body["lifecycle_changed_at"] is None
    assert body["org_id"] and body["site_id"] and body["id"]


def test_create_company_accepts_caller_org_and_site(client) -> None:
    org_id = "11111111-1111-1111-1111-111111111111"
    site_id = "22222222-2222-2222-2222-222222222222"
    response = client.post(
        "/api/crm/companies",
        json={
            "name": "示例企业",
            "uscc": "91350100M000100Y43",
            "industry_code": "I",
            "org_id": org_id,
            "site_id": site_id,
        },
    )
    assert response.status_code == 201
    assert response.json()["org_id"] == org_id
    assert response.json()["site_id"] == site_id


def test_create_company_rejects_bad_uscc(client) -> None:
    response = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100Y44", "industry_code": "I"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "CRM_USCC_INVALID"


def test_create_company_rejects_bad_name(client) -> None:
    response = client.post(
        "/api/crm/companies",
        json={"name": " A ", "uscc": "91350100M000100Y43", "industry_code": "I"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "CRM_NAME_INVALID"


def test_create_company_rejects_bad_industry(client) -> None:
    response = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100Y43", "industry_code": "99"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "CRM_INDUSTRY_INVALID"


def test_patch_company_normalizes_supplied_fields(client) -> None:
    created = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100Y43", "industry_code": "I"},
    ).json()
    response = client.patch(
        f"/api/crm/companies/{created['id']}",
        json={"name": "  某某（北京）  科技  ", "industry_code": "65"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "某某（北京） 科技"
    assert body["industry_code"] == "65"
    assert body["uscc"] == "91350100M000100Y43"


def test_patch_company_rejects_bad_uscc_without_partial_write(client) -> None:
    created = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100Y43", "industry_code": "I"},
    ).json()
    response = client.patch(
        f"/api/crm/companies/{created['id']}",
        json={"name": "新名称", "uscc": "91350100M000100Y44"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "CRM_USCC_INVALID"
    current = client.get(f"/api/crm/companies/{created['id']}").json()
    assert current["name"] == "示例企业"


def test_patch_company_rejects_empty_payload(client) -> None:
    created = client.post(
        "/api/crm/companies",
        json={"name": "示例企业", "uscc": "91350100M000100Y43", "industry_code": "I"},
    ).json()
    response = client.patch(f"/api/crm/companies/{created['id']}", json={})
    assert response.status_code == 422
    assert response.json()["code"] == "CRM_COMPANY_UPDATE_EMPTY"


def test_get_unknown_company_returns_404(client) -> None:
    response = client.get("/api/crm/companies/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 404
    assert response.json()["code"] == "CRM_COMPANY_NOT_FOUND"


def test_healthz(client) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
