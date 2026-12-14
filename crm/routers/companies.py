"""Company create/read/update endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from crm.db import get_db
from crm.schemas import CompanyCreate, CompanyRead, CompanyUpdate
from crm.services.companies import create_company, get_company_or_404, update_company

router = APIRouter(prefix="/api/crm/companies", tags=["companies"])


@router.post("", response_model=CompanyRead, status_code=201)
def create_company_endpoint(
    payload: CompanyCreate, db: Session = Depends(get_db)
) -> CompanyRead:
    return create_company(db, payload)


@router.get("/{company_id}", response_model=CompanyRead)
def get_company_endpoint(
    company_id: uuid.UUID, db: Session = Depends(get_db)
) -> CompanyRead:
    return get_company_or_404(db, company_id)


@router.patch("/{company_id}", response_model=CompanyRead)
def update_company_endpoint(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
) -> CompanyRead:
    company = get_company_or_404(db, company_id)
    return update_company(db, company, payload)
