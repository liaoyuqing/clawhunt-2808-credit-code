"""Pydantic request and response models."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CompanyCreate(BaseModel):
    name: str = Field(description="企业名称，服务端会做规范化")
    uscc: str = Field(description="统一社会信用代码，服务端会做规范化与校验")
    industry_code: str = Field(description="GB/T 4754-2017 门类或大类代码")
    org_id: uuid.UUID | None = None
    site_id: uuid.UUID | None = None
    created_by: uuid.UUID | None = None


class CompanyUpdate(BaseModel):
    name: str | None = None
    uscc: str | None = None
    industry_code: str | None = None


class LifecycleRequest(BaseModel):
    to_status: str
    reason: str | None = None


class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    name: str
    uscc: str
    industry_code: str
    status: str
    lifecycle_changed_at: datetime | None
    lifecycle_reason: str | None
    created_at: datetime
    created_by: uuid.UUID | None
    updated_at: datetime
    deleted_at: datetime | None
