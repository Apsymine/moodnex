from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DailyMetricRead(BaseModel):
    id: UUID
    location_id: UUID
    date: date
    source: str
    sessions: int
    users: int
    pageviews: int
    conversions: int
    revenue: Decimal
    conversion_rate: Decimal
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdsMetricRead(BaseModel):
    id: UUID
    location_id: UUID
    date: date
    platform: str
    campaign_name: Optional[str] = None
    impressions: int
    clicks: int
    spend: Decimal
    conversions: int
    cpa: Decimal
    roas: Decimal
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LocalMetricRead(BaseModel):
    id: UUID
    location_id: UUID
    date: date
    views: int
    calls: int
    website_clicks: int
    directions: int
    reviews_count: int
    average_rating: Optional[Decimal] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
