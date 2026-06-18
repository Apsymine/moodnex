from __future__ import annotations

from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.models import User
from app.schemas.dashboard import DashboardOverview, LocationPerformance, TrendPoint
from app.services.dashboard_service import (
    compare_locations,
    get_dashboard_overview,
    get_google_ads_dashboard,
    get_location_performance,
    get_location_trends,
)
from app.services.google_ga4_service import fetch_ga4_site_audit, fetch_search_console_dashboard


router = APIRouter()


@router.get("/overview", response_model=DashboardOverview)
def read_dashboard_overview(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DashboardOverview:
    return get_dashboard_overview(db, current_user.tenant_id, start_date, end_date)


@router.get("/search-console")
def read_search_console_dashboard(
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    try:
        return fetch_search_console_dashboard(db, current_user.tenant_id, days=days)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/google-ads")
def read_google_ads_dashboard(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return get_google_ads_dashboard(db, current_user.tenant_id, start_date, end_date)


@router.get("/site-audit")
def read_site_audit(
    location_id: Optional[UUID] = None,
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    try:
        return fetch_ga4_site_audit(db, current_user.tenant_id, location_id=location_id, days=days)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/locations/{location_id}", response_model=LocationPerformance)
def read_location_performance(
    location_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationPerformance:
    performance = get_location_performance(db, current_user.tenant_id, location_id, start_date, end_date)
    if performance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )
    return performance


@router.get("/locations/{location_id}/trends", response_model=List[TrendPoint])
def read_location_trends(
    location_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> List[TrendPoint]:
    trends = get_location_trends(db, current_user.tenant_id, location_id, start_date, end_date)
    if trends is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )
    return trends


@router.get("/compare", response_model=List[LocationPerformance])
def read_location_comparison(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> List[LocationPerformance]:
    return compare_locations(db, current_user.tenant_id, start_date, end_date)
