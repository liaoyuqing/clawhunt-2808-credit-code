"""Lifecycle transition table tests: legal edges, 409 details, reason policy."""

from __future__ import annotations

import pytest

from crm.lifecycle import (
    LIFECYCLE_EDGES,
    LIFECYCLE_STATUSES,
    REASON_MAX_LENGTH,
    allowed_targets,
)

LEGAL_TRANSITIONS = [
    ("prospect", "signing", None),
    ("signing", "prospect", None),
    ("signing", "active", None),
    ("active", "at_risk", "客户续约风险"),
    ("at_risk", "active", "风险已解除"),
    ("active", "churned", "合同到期不再续约"),
    ("at_risk", "churned", "客户确认流失"),
    ("churned", "signing", "客户重新签约"),
]

ILLEGAL_TRANSITIONS = [
    ("prospect", "active", ["signing"]),
    ("prospect", "churned", ["signing"]),
    ("signing", "at_risk", ["active", "prospect"]),
    ("active", "signing", ["at_risk", "churned"]),
    ("at_risk", "signing", ["active", "churned"]),
    ("churned", "active", ["signing"]),
    ("churned", "prospect", ["signing"]),
]

REASON_CASES = [
    ("churned", None, 422, "churned_missing_reason"),
    ("churned", "  ", 422, "churned_blank_reason"),
    ("churned", "短", 422, "churned_one_character"),
    ("churned", "风险", 200, "churned_two_characters"),
    ("churned", "甲" * 200, 200, "churned_200_characters"),
    ("churned", "甲" * 201, 422, "churned_201_characters"),
    ("at_risk", None, 422, "at_risk_missing_reason"),
    ("at_risk", "风险", 200, "at_risk_two_characters"),
]


def _post_transition(client, company_id: str, target: str, reason: str | None = None):
    payload: dict[str, object] = {"to_status": target}
    if reason is not None:
        payload["reason"] = reason
    return client.post(f"/api/crm/companies/{company_id}/lifecycle", json=payload)


def test_transition_table_has_eight_edges_and_covers_all_statuses() -> None:
    assert set(LIFECYCLE_EDGES) == set(LIFECYCLE_STATUSES)
    assert sum(len(targets) for targets in LIFECYCLE_EDGES.values()) == 8
    reachable = {target for targets in LIFECYCLE_EDGES.values() for target in targets}
    assert reachable == set(LIFECYCLE_STATUSES)
    assert allowed_targets("active") == ["at_risk", "churned"]
    assert allowed_targets("unknown-status") == []


def test_lifecycle_statuses_are_frozen_tuple() -> None:
    assert LIFECYCLE_STATUSES == ("prospect", "signing", "active", "at_risk", "churned")
    assert REASON_MAX_LENGTH == 200


def test_eight_legal_transitions(client, company_factory, set_status) -> None:
    assert len(LEGAL_TRANSITIONS) == 8
    for source, target, reason in LEGAL_TRANSITIONS:
        company = company_factory()
        set_status(company["id"], source)
        response = _post_transition(client, company["id"], target, reason)
        assert response.status_code == 200, (source, target, response.text)
        body = response.json()
        assert body["status"] == target
        assert body["lifecycle_changed_at"] is not None
        assert body["lifecycle_reason"] == reason


@pytest.mark.parametrize(
    ("source", "target", "expected_allowed"),
    ILLEGAL_TRANSITIONS,
    ids=[f"{source}_to_{target}" for source, target, _ in ILLEGAL_TRANSITIONS],
)
def test_illegal_transitions_return_409_with_allowed_targets(
    client, company_factory, set_status, source, target, expected_allowed
) -> None:
    company = company_factory()
    set_status(company["id"], source)
    response = _post_transition(client, company["id"], target)
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "CRM_LIFECYCLE_INVALID_TRANSITION"
    assert body["details"]["current"] == source
    assert body["details"]["allowed"] == expected_allowed
    assert body["details"]["requested"] == target


def test_illegal_transition_case_count_is_at_least_six() -> None:
    assert len(ILLEGAL_TRANSITIONS) >= 6


@pytest.mark.parametrize(
    ("target", "reason", "expected_status", "case_id"),
    REASON_CASES,
    ids=[case[3] for case in REASON_CASES],
)
def test_reason_policy(client, company_factory, set_status, target, reason, expected_status, case_id):
    company = company_factory()
    set_status(company["id"], "active")
    response = _post_transition(client, company["id"], target, reason)
    assert response.status_code == expected_status, response.text
    body = response.json()
    if expected_status == 422:
        assert body["code"] in {
            "CRM_LIFECYCLE_REASON_REQUIRED",
            "CRM_LIFECYCLE_REASON_INVALID",
        }
    else:
        assert body["status"] == target


def test_transition_to_active_needs_no_reason(client, company_factory, set_status) -> None:
    company = company_factory()
    set_status(company["id"], "signing")
    response = _post_transition(client, company["id"], "active")
    assert response.status_code == 200
    assert response.json()["status"] == "active"


def test_unknown_status_is_rejected_with_422(client, company_factory) -> None:
    company = company_factory()
    response = _post_transition(client, company["id"], "archived")
    assert response.status_code == 422
    assert response.json()["code"] == "CRM_LIFECYCLE_STATUS_INVALID"


def test_unknown_company_returns_404(client) -> None:
    response = _post_transition(client, "00000000-0000-0000-0000-000000000001", "signing")
    assert response.status_code == 404
    assert response.json()["code"] == "CRM_COMPANY_NOT_FOUND"
