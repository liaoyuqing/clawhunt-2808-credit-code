"""Lifecycle transition endpoint, driven by the LIFECYCLE_EDGES table."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from crm.db import get_db
from crm.schemas import CompanyRead, LifecycleRequest
from crm.services.companies import get_company_or_404, transition_company

router = APIRouter(prefix="/api/crm/companies", tags=["lifecycle"])


@router.post("/{company_id}/lifecycle", response_model=CompanyRead)
def change_lifecycle_endpoint(
    company_id: uuid.UUID,
    payload: LifecycleRequest,
    db: Session = Depends(get_db),
) -> CompanyRead:
    company = get_company_or_404(db, company_id)
    return transition_company(db, company, payload.to_status, payload.reason)
