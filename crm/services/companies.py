"""Company service: normalization/validation hooks plus lifecycle transitions."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from crm.errors import ApiError
from crm.lifecycle import (
    LIFECYCLE_EDGES,
    LIFECYCLE_STATUSES,
    REASON_MAX_LENGTH,
    REASON_MIN_LENGTH,
    REASON_REQUIRED_TARGETS,
    allowed_targets,
)
from crm.models import Company, utcnow
from crm.schemas import CompanyCreate, CompanyUpdate
from crm.validation.industry import normalize_industry_code
from crm.validation.normalize import normalize_company_name
from crm.validation.uscc import validate_uscc


def create_company(db: Session, data: CompanyCreate) -> Company:
    """Normalize and validate before persisting a new company."""
    company = Company(
        name=normalize_company_name(data.name),
        uscc=validate_uscc(data.uscc),
        industry_code=normalize_industry_code(data.industry_code),
        status="prospect",
        org_id=data.org_id or uuid.uuid4(),
        site_id=data.site_id or uuid.uuid4(),
        created_by=data.created_by,
    )
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def update_company(db: Session, company: Company, data: CompanyUpdate) -> Company:
    """Normalize and validate only the fields supplied by the caller."""
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise ApiError(422, "CRM_COMPANY_UPDATE_EMPTY", "至少需要提供一个待更新字段")

    normalized: dict[str, str] = {}
    if "name" in changes:
        normalized["name"] = normalize_company_name(changes["name"])
    if "uscc" in changes:
        normalized["uscc"] = validate_uscc(changes["uscc"])
    if "industry_code" in changes:
        normalized["industry_code"] = normalize_industry_code(changes["industry_code"])

    # Assign only after every supplied field passed validation, so a rejected
    # PATCH cannot leave a half-updated ORM object in the session.
    for field, value in normalized.items():
        setattr(company, field, value)

    company.updated_at = utcnow()
    db.commit()
    db.refresh(company)
    return company


def get_company_or_404(db: Session, company_id: uuid.UUID) -> Company:
    company = db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise ApiError(404, "CRM_COMPANY_NOT_FOUND", "企业不存在", {"company_id": str(company_id)})
    return company


def transition_company(
    db: Session, company: Company, to_status: str, reason: str | None
) -> Company:
    """Apply the transition table, then the reason policy for the target."""
    target = (to_status or "").strip().lower()
    if target not in LIFECYCLE_STATUSES:
        raise ApiError(
            422,
            "CRM_LIFECYCLE_STATUS_INVALID",
            "目标状态不在生命周期状态集合中",
            {"requested": to_status, "allowed_statuses": list(LIFECYCLE_STATUSES)},
        )

    current = company.status
    allowed = LIFECYCLE_EDGES.get(current, frozenset())
    if target not in allowed:
        raise ApiError(
            409,
            "CRM_LIFECYCLE_INVALID_TRANSITION",
            "当前状态不允许流转到目标状态",
            {"current": current, "allowed": allowed_targets(current), "requested": target},
        )

    reason_text = (reason or "").strip()
    if target in REASON_REQUIRED_TARGETS:
        if not reason_text:
            raise ApiError(
                422,
                "CRM_LIFECYCLE_REASON_REQUIRED",
                "转入该状态必须填写原因",
                {
                    "target": target,
                    "min_length": REASON_MIN_LENGTH,
                    "max_length": REASON_MAX_LENGTH,
                },
            )
        if not REASON_MIN_LENGTH <= len(reason_text) <= REASON_MAX_LENGTH:
            raise ApiError(
                422,
                "CRM_LIFECYCLE_REASON_INVALID",
                "流转原因长度必须为 2-200 个字符",
                {"target": target, "length": len(reason_text)},
            )
    elif len(reason_text) > REASON_MAX_LENGTH:
        raise ApiError(
            422,
            "CRM_LIFECYCLE_REASON_INVALID",
            "流转原因不能超过 200 个字符",
            {"target": target, "length": len(reason_text)},
        )

    company.status = target
    company.lifecycle_changed_at = utcnow()
    company.lifecycle_reason = reason_text or None
    company.updated_at = utcnow()
    db.commit()
    db.refresh(company)
    return company
