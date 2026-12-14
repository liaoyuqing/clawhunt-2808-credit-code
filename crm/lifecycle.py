"""Declarative lifecycle transition table (data, not nested if branches)."""

from __future__ import annotations

LIFECYCLE_STATUSES: tuple[str, ...] = ("prospect", "signing", "active", "at_risk", "churned")

# Eight legal edges of the membership-space CRM. Change this mapping to change
# behaviour; the service and the tests both read it.
LIFECYCLE_EDGES: dict[str, frozenset[str]] = {
    "prospect": frozenset({"signing"}),
    "signing": frozenset({"prospect", "active"}),
    "active": frozenset({"at_risk", "churned"}),
    "at_risk": frozenset({"active", "churned"}),
    "churned": frozenset({"signing"}),
}

REASON_REQUIRED_TARGETS: frozenset[str] = frozenset({"at_risk", "churned"})
REASON_MIN_LENGTH = 2
REASON_MAX_LENGTH = 200


def allowed_targets(current_status: str) -> list[str]:
    """Return the sorted target statuses for the current status."""
    return sorted(LIFECYCLE_EDGES.get(current_status, frozenset()))
