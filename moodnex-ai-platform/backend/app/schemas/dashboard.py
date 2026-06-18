from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel


class KpiSummary(BaseModel):
    total_sessions: int
    total_users: int
    total_conversions: int
    total_revenue: Decimal
    total_spend: Decimal
    average_conversion_rate: Decimal
    average_cpa: Decimal
    average_roas: Decimal


class LocationPerformance(BaseModel):
    location_id: UUID
    location_name: str
    city: Optional[str] = None
    country: Optional[str] = None
    sessions: int
    conversions: int
    revenue: Decimal
    spend: Decimal
    cpa: Decimal
    roas: Decimal
    conversion_rate: Decimal


class DashboardOverview(BaseModel):
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    summary: KpiSummary
    locations: List[LocationPerformance]


class TrendPoint(BaseModel):
    date: date
    sessions: int
    conversions: int
    revenue: Decimal
    spend: Decimal
