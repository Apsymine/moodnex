from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


InsightStatus = Literal["open", "in_progress", "resolved", "dismissed"]


class InsightRead(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: Optional[UUID] = None
    title: str
    description: str
    recommendation: Optional[str] = None
    priority: str
    category: Optional[str] = None
    status: InsightStatus
    generated_by: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InsightGenerateRequest(BaseModel):
    location_id: Optional[UUID] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    use_ai: bool = True


class InsightGenerateResponse(BaseModel):
    generated_count: int
    insights: list[InsightRead]


class InsightStatusUpdate(BaseModel):
    status: InsightStatus = Field(...)
