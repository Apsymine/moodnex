from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TenantCreate(BaseModel):
    name: str
    industry: Optional[str] = None


class TenantRead(BaseModel):
    id: UUID
    name: str
    industry: Optional[str] = None
    plan: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
