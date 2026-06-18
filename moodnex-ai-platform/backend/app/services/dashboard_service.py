from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, List, Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import AdsMetric, DailyMetric, Location
from app.schemas.dashboard import DashboardOverview, KpiSummary, LocationPerformance, TrendPoint


ZERO = Decimal("0")


def _decimal(value) -> Decimal:
    return Decimal(value or 0)


def _ratio(numerator, denominator) -> Decimal:
    numerator_decimal = _decimal(numerator)
    denominator_decimal = _decimal(denominator)
    if denominator_decimal == ZERO:
        return ZERO
    return numerator_decimal / denominator_decimal


def _date_filters(model, start_date: Optional[date], end_date: Optional[date]):
    filters = []
    if start_date is not None:
        filters.append(model.date >= start_date)
    if end_date is not None:
        filters.append(model.date <= end_date)
    return filters


def _build_ads_summary(rows: list[Any]) -> dict[str, Any]:
    impressions = sum(int(row.impressions or 0) for row in rows)
    clicks = sum(int(row.clicks or 0) for row in rows)
    spend = sum((_decimal(row.spend) for row in rows), ZERO)
    conversions = sum(int(row.conversions or 0) for row in rows)
    revenue_proxy = spend * _ratio(sum((_decimal(row.roas) * _decimal(row.spend) for row in rows), ZERO), spend)

    return {
        "impressions": impressions,
        "clicks": clicks,
        "spend": spend,
        "conversions": conversions,
        "ctr": _ratio(clicks, impressions),
        "cpa": _ratio(spend, conversions),
        "roas": _ratio(revenue_proxy, spend),
    }


def _daily_by_location_subquery(db: Session, tenant_id: UUID, start_date: Optional[date], end_date: Optional[date]):
    return (
        db.query(
            DailyMetric.location_id.label("location_id"),
            func.coalesce(func.sum(DailyMetric.sessions), 0).label("sessions"),
            func.coalesce(func.sum(DailyMetric.users), 0).label("users"),
            func.coalesce(func.sum(DailyMetric.conversions), 0).label("daily_conversions"),
            func.coalesce(func.sum(DailyMetric.revenue), 0).label("revenue"),
        )
        .filter(DailyMetric.tenant_id == tenant_id, *_date_filters(DailyMetric, start_date, end_date))
        .group_by(DailyMetric.location_id)
        .subquery()
    )


def _ads_by_location_subquery(db: Session, tenant_id: UUID, start_date: Optional[date], end_date: Optional[date]):
    return (
        db.query(
            AdsMetric.location_id.label("location_id"),
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
            func.coalesce(func.sum(AdsMetric.conversions), 0).label("ads_conversions"),
        )
        .filter(AdsMetric.tenant_id == tenant_id, *_date_filters(AdsMetric, start_date, end_date))
        .group_by(AdsMetric.location_id)
        .subquery()
    )


def _build_location_performance(row) -> LocationPerformance:
    sessions = int(row.sessions or 0)
    daily_conversions = int(row.daily_conversions or 0)
    ads_conversions = int(row.ads_conversions or 0)
    conversions = daily_conversions + ads_conversions
    revenue = _decimal(row.revenue)
    spend = _decimal(row.spend)

    return LocationPerformance(
        location_id=row.location_id,
        location_name=row.location_name,
        city=row.city,
        country=row.country,
        sessions=sessions,
        conversions=conversions,
        revenue=revenue,
        spend=spend,
        cpa=_ratio(spend, conversions),
        roas=_ratio(revenue, spend),
        conversion_rate=_ratio(conversions, sessions),
    )


def compare_locations(
    db: Session,
    tenant_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[LocationPerformance]:
    daily = _daily_by_location_subquery(db, tenant_id, start_date, end_date)
    ads = _ads_by_location_subquery(db, tenant_id, start_date, end_date)

    rows = (
        db.query(
            Location.id.label("location_id"),
            Location.name.label("location_name"),
            Location.city.label("city"),
            Location.country.label("country"),
            func.coalesce(daily.c.sessions, 0).label("sessions"),
            func.coalesce(daily.c.daily_conversions, 0).label("daily_conversions"),
            func.coalesce(daily.c.revenue, 0).label("revenue"),
            func.coalesce(ads.c.spend, 0).label("spend"),
            func.coalesce(ads.c.ads_conversions, 0).label("ads_conversions"),
        )
        .outerjoin(daily, daily.c.location_id == Location.id)
        .outerjoin(ads, ads.c.location_id == Location.id)
        .filter(Location.tenant_id == tenant_id, Location.is_active.is_(True))
        .order_by(Location.name.asc())
        .all()
    )
    return [_build_location_performance(row) for row in rows]


def get_dashboard_overview(
    db: Session,
    tenant_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> DashboardOverview:
    locations = compare_locations(db, tenant_id, start_date, end_date)
    total_sessions = sum(location.sessions for location in locations)
    total_users = int(
        db.query(func.coalesce(func.sum(DailyMetric.users), 0))
        .join(Location, Location.id == DailyMetric.location_id)
        .filter(
            DailyMetric.tenant_id == tenant_id,
            Location.tenant_id == tenant_id,
            Location.is_active.is_(True),
            *_date_filters(DailyMetric, start_date, end_date),
        )
        .scalar()
        or 0
    )
    total_conversions = sum(location.conversions for location in locations)
    total_revenue = sum((location.revenue for location in locations), ZERO)
    total_spend = sum((location.spend for location in locations), ZERO)

    period_row = (
        db.query(func.min(DailyMetric.date), func.max(DailyMetric.date))
        .filter(DailyMetric.tenant_id == tenant_id, *_date_filters(DailyMetric, start_date, end_date))
        .first()
    )

    return DashboardOverview(
        period_start=start_date or period_row[0],
        period_end=end_date or period_row[1],
        summary=KpiSummary(
            total_sessions=total_sessions,
            total_users=total_users,
            total_conversions=total_conversions,
            total_revenue=total_revenue,
            total_spend=total_spend,
            average_conversion_rate=_ratio(total_conversions, total_sessions),
            average_cpa=_ratio(total_spend, total_conversions),
            average_roas=_ratio(total_revenue, total_spend),
        ),
        locations=locations,
    )


def get_google_ads_dashboard(
    db: Session,
    tenant_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict[str, Any]:
    filters = [
        AdsMetric.tenant_id == tenant_id,
        AdsMetric.platform == "google_ads",
        *_date_filters(AdsMetric, start_date, end_date),
    ]
    rows = db.query(AdsMetric).filter(*filters).all()
    connected_locations = (
        db.query(Location)
        .filter(
            Location.tenant_id == tenant_id,
            Location.is_active.is_(True),
            Location.google_ads_customer_id.isnot(None),
        )
        .order_by(Location.updated_at.desc())
        .all()
    )
    if not rows and not connected_locations:
        return {
            "status": "not_connected",
            "summary": {
                "impressions": 0,
                "clicks": 0,
                "spend": ZERO,
                "conversions": 0,
                "ctr": ZERO,
                "cpa": ZERO,
                "roas": ZERO,
            },
            "connected_locations": [],
            "top_campaigns": [],
        }

    campaign_rows = (
        db.query(
            AdsMetric.campaign_name.label("campaign_name"),
            AdsMetric.platform.label("platform"),
            func.coalesce(func.sum(AdsMetric.impressions), 0).label("impressions"),
            func.coalesce(func.sum(AdsMetric.clicks), 0).label("clicks"),
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
            func.coalesce(func.sum(AdsMetric.conversions), 0).label("conversions"),
            func.coalesce(func.avg(AdsMetric.roas), 0).label("roas"),
        )
        .filter(*filters)
        .group_by(AdsMetric.campaign_name, AdsMetric.platform)
        .order_by(func.coalesce(func.sum(AdsMetric.spend), 0).desc())
        .limit(10)
        .all()
    )

    return {
        "status": "connected" if rows else "connected_no_data",
        "summary": _build_ads_summary(rows),
        "connected_locations": [
            {
                "location_id": str(location.id),
                "name": location.name,
                "customer_id": location.google_ads_customer_id,
            }
            for location in connected_locations
        ],
        "top_campaigns": [
            {
                "campaign_name": row.campaign_name or "Unassigned campaign",
                "platform": row.platform,
                "impressions": int(row.impressions or 0),
                "clicks": int(row.clicks or 0),
                "spend": _decimal(row.spend),
                "conversions": int(row.conversions or 0),
                "ctr": _ratio(row.clicks, row.impressions),
                "cpa": _ratio(row.spend, row.conversions),
                "roas": _decimal(row.roas),
            }
            for row in campaign_rows
        ],
    }


def get_location_performance(
    db: Session,
    tenant_id: UUID,
    location_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Optional[LocationPerformance]:
    daily = _daily_by_location_subquery(db, tenant_id, start_date, end_date)
    ads = _ads_by_location_subquery(db, tenant_id, start_date, end_date)

    row = (
        db.query(
            Location.id.label("location_id"),
            Location.name.label("location_name"),
            Location.city.label("city"),
            Location.country.label("country"),
            func.coalesce(daily.c.sessions, 0).label("sessions"),
            func.coalesce(daily.c.daily_conversions, 0).label("daily_conversions"),
            func.coalesce(daily.c.revenue, 0).label("revenue"),
            func.coalesce(ads.c.spend, 0).label("spend"),
            func.coalesce(ads.c.ads_conversions, 0).label("ads_conversions"),
        )
        .outerjoin(daily, daily.c.location_id == Location.id)
        .outerjoin(ads, ads.c.location_id == Location.id)
        .filter(
            Location.tenant_id == tenant_id,
            Location.id == location_id,
            Location.is_active.is_(True),
        )
        .first()
    )
    if row is None:
        return None
    return _build_location_performance(row)


def get_location_trends(
    db: Session,
    tenant_id: UUID,
    location_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Optional[List[TrendPoint]]:
    location_exists = (
        db.query(Location.id)
        .filter(
            Location.tenant_id == tenant_id,
            Location.id == location_id,
            Location.is_active.is_(True),
        )
        .first()
    )
    if location_exists is None:
        return None

    daily = (
        db.query(
            DailyMetric.date.label("date"),
            func.coalesce(func.sum(DailyMetric.sessions), 0).label("sessions"),
            func.coalesce(func.sum(DailyMetric.conversions), 0).label("conversions"),
            func.coalesce(func.sum(DailyMetric.revenue), 0).label("revenue"),
        )
        .filter(
            DailyMetric.tenant_id == tenant_id,
            DailyMetric.location_id == location_id,
            *_date_filters(DailyMetric, start_date, end_date),
        )
        .group_by(DailyMetric.date)
        .subquery()
    )
    ads = (
        db.query(
            AdsMetric.date.label("date"),
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
            func.coalesce(func.sum(AdsMetric.conversions), 0).label("ads_conversions"),
        )
        .filter(
            AdsMetric.tenant_id == tenant_id,
            AdsMetric.location_id == location_id,
            *_date_filters(AdsMetric, start_date, end_date),
        )
        .group_by(AdsMetric.date)
        .subquery()
    )

    rows = (
        db.query(
            daily.c.date.label("date"),
            func.coalesce(daily.c.sessions, 0).label("sessions"),
            func.coalesce(daily.c.conversions, 0).label("conversions"),
            func.coalesce(daily.c.revenue, 0).label("revenue"),
            func.coalesce(ads.c.spend, 0).label("spend"),
            func.coalesce(ads.c.ads_conversions, 0).label("ads_conversions"),
        )
        .outerjoin(ads, ads.c.date == daily.c.date)
        .order_by(daily.c.date.asc())
        .all()
    )

    return [
        TrendPoint(
            date=row.date,
            sessions=int(row.sessions or 0),
            conversions=int(row.conversions or 0) + int(row.ads_conversions or 0),
            revenue=_decimal(row.revenue),
            spend=_decimal(row.spend),
        )
        for row in rows
    ]
