from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AdsMetric, DailyMetric, Insight, Location


ALLOWED_STATUSES = {"open", "in_progress", "resolved", "dismissed"}
ZERO = Decimal("0")


def _decimal(value: Any) -> Decimal:
    return Decimal(value or 0)


def _ratio(numerator: Any, denominator: Any) -> Decimal:
    denominator_decimal = _decimal(denominator)
    if denominator_decimal == ZERO:
        return ZERO
    return _decimal(numerator) / denominator_decimal


def _percent_change(current: Decimal, previous: Decimal) -> Optional[Decimal]:
    if previous == ZERO:
        return None
    return (current - previous) / previous


def _date_filters(model, start_date: Optional[date], end_date: Optional[date]):
    filters = []
    if start_date is not None:
        filters.append(model.date >= start_date)
    if end_date is not None:
        filters.append(model.date <= end_date)
    return filters


def _location_filter(model, location_id: Optional[UUID]):
    return [model.location_id == location_id] if location_id is not None else []


def _max_metric_date(db: Session, tenant_id: UUID, location_id: Optional[UUID], end_date: Optional[date]) -> Optional[date]:
    daily_max = (
        db.query(func.max(DailyMetric.date))
        .filter(
            DailyMetric.tenant_id == tenant_id,
            *_location_filter(DailyMetric, location_id),
            *([DailyMetric.date <= end_date] if end_date is not None else []),
        )
        .scalar()
    )
    ads_max = (
        db.query(func.max(AdsMetric.date))
        .filter(
            AdsMetric.tenant_id == tenant_id,
            *_location_filter(AdsMetric, location_id),
            *([AdsMetric.date <= end_date] if end_date is not None else []),
        )
        .scalar()
    )
    dates = [metric_date for metric_date in (daily_max, ads_max) if metric_date is not None]
    return max(dates) if dates else None


def _aggregate_daily(
    db: Session,
    tenant_id: UUID,
    period_start: date,
    period_end: date,
    location_id: Optional[UUID] = None,
) -> dict[str, Decimal]:
    row = (
        db.query(
            func.coalesce(func.sum(DailyMetric.sessions), 0).label("sessions"),
            func.coalesce(func.sum(DailyMetric.conversions), 0).label("conversions"),
            func.coalesce(func.sum(DailyMetric.revenue), 0).label("revenue"),
        )
        .filter(
            DailyMetric.tenant_id == tenant_id,
            DailyMetric.date >= period_start,
            DailyMetric.date <= period_end,
            *_location_filter(DailyMetric, location_id),
        )
        .first()
    )
    conversions = _decimal(row.conversions)
    sessions = _decimal(row.sessions)
    return {
        "sessions": sessions,
        "conversions": conversions,
        "revenue": _decimal(row.revenue),
        "conversion_rate": _ratio(conversions, sessions),
    }


def _aggregate_ads(
    db: Session,
    tenant_id: UUID,
    period_start: date,
    period_end: date,
    location_id: Optional[UUID] = None,
) -> dict[str, Decimal]:
    row = (
        db.query(
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
            func.coalesce(func.sum(AdsMetric.conversions), 0).label("conversions"),
            func.coalesce(func.sum(DailyMetric.revenue), 0).label("revenue"),
        )
        .select_from(AdsMetric)
        .outerjoin(
            DailyMetric,
            (DailyMetric.tenant_id == AdsMetric.tenant_id)
            & (DailyMetric.location_id == AdsMetric.location_id)
            & (DailyMetric.date == AdsMetric.date),
        )
        .filter(
            AdsMetric.tenant_id == tenant_id,
            AdsMetric.date >= period_start,
            AdsMetric.date <= period_end,
            *_location_filter(AdsMetric, location_id),
        )
        .first()
    )
    spend = _decimal(row.spend)
    conversions = _decimal(row.conversions)
    revenue = _decimal(row.revenue)
    return {
        "spend": spend,
        "conversions": conversions,
        "revenue": revenue,
        "cpa": _ratio(spend, conversions),
        "roas": _ratio(revenue, spend),
    }


def _insight(
    title: str,
    description: str,
    recommendation: str,
    priority: str,
    category: str,
    location_id: Optional[UUID] = None,
    generated_by: str = "rules",
) -> dict[str, Any]:
    return {
        "location_id": location_id,
        "title": title,
        "description": description,
        "recommendation": recommendation,
        "priority": priority,
        "category": category,
        "status": "open",
        "generated_by": generated_by,
    }


def _generate_period_insights(
    db: Session,
    tenant_id: UUID,
    location_id: Optional[UUID],
    current_start: date,
    current_end: date,
    previous_start: date,
    previous_end: date,
) -> list[dict[str, Any]]:
    insights: list[dict[str, Any]] = []
    current_daily = _aggregate_daily(db, tenant_id, current_start, current_end, location_id)
    previous_daily = _aggregate_daily(db, tenant_id, previous_start, previous_end, location_id)
    current_ads = _aggregate_ads(db, tenant_id, current_start, current_end, location_id)
    previous_ads = _aggregate_ads(db, tenant_id, previous_start, previous_end, location_id)

    sessions_change = _percent_change(current_daily["sessions"], previous_daily["sessions"])
    if sessions_change is not None and sessions_change < Decimal("-0.20"):
        insights.append(
            _insight(
                title="Traffic dropped significantly",
                description=(
                    f"Sessions fell by {abs(sessions_change):.1%} over the last 7 days "
                    f"compared with the previous 7 days."
                ),
                recommendation="Review acquisition channels, SEO visibility and campaign performance.",
                priority="high",
                category="traffic",
                location_id=location_id,
            )
        )

    conversion_rate_change = _percent_change(current_daily["conversion_rate"], previous_daily["conversion_rate"])
    if conversion_rate_change is not None and conversion_rate_change < Decimal("-0.15"):
        insights.append(
            _insight(
                title="Conversion rate dropped significantly",
                description=(
                    f"Conversion rate fell by {abs(conversion_rate_change):.1%} over the last 7 days "
                    f"compared with the previous 7 days."
                ),
                recommendation="Review landing pages, forms and user journey friction.",
                priority="high",
                category="conversion",
                location_id=location_id,
            )
        )

    cpa_change = _percent_change(current_ads["cpa"], previous_ads["cpa"])
    if cpa_change is not None and cpa_change > Decimal("0.15"):
        priority = "high" if cpa_change > Decimal("0.30") else "medium"
        insights.append(
            _insight(
                title="CPA increased significantly",
                description=(
                    f"CPA increased by {cpa_change:.1%} over the last 7 days "
                    f"compared with the previous 7 days."
                ),
                recommendation="Review campaigns, targeting and budget allocation.",
                priority=priority,
                category="paid_media",
                location_id=location_id,
            )
        )

    roas_change = _percent_change(current_ads["roas"], previous_ads["roas"])
    if roas_change is not None and roas_change < Decimal("-0.20"):
        insights.append(
            _insight(
                title="ROAS dropped significantly",
                description=(
                    f"ROAS fell by {abs(roas_change):.1%} over the last 7 days "
                    f"compared with the previous 7 days."
                ),
                recommendation="Review campaign profitability and revenue tracking.",
                priority="high",
                category="revenue",
                location_id=location_id,
            )
        )

    return insights


def _location_performance(
    db: Session,
    tenant_id: UUID,
    start_date: Optional[date],
    end_date: Optional[date],
) -> list[dict[str, Any]]:
    daily = (
        db.query(
            DailyMetric.location_id.label("location_id"),
            func.coalesce(func.sum(DailyMetric.sessions), 0).label("sessions"),
            func.coalesce(func.sum(DailyMetric.conversions), 0).label("daily_conversions"),
            func.coalesce(func.sum(DailyMetric.revenue), 0).label("revenue"),
        )
        .filter(DailyMetric.tenant_id == tenant_id, *_date_filters(DailyMetric, start_date, end_date))
        .group_by(DailyMetric.location_id)
        .subquery()
    )
    ads = (
        db.query(
            AdsMetric.location_id.label("location_id"),
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
            func.coalesce(func.sum(AdsMetric.conversions), 0).label("ads_conversions"),
        )
        .filter(AdsMetric.tenant_id == tenant_id, *_date_filters(AdsMetric, start_date, end_date))
        .group_by(AdsMetric.location_id)
        .subquery()
    )
    rows = (
        db.query(
            Location.id.label("location_id"),
            Location.name.label("location_name"),
            func.coalesce(daily.c.sessions, 0).label("sessions"),
            func.coalesce(daily.c.daily_conversions, 0).label("daily_conversions"),
            func.coalesce(daily.c.revenue, 0).label("revenue"),
            func.coalesce(ads.c.spend, 0).label("spend"),
            func.coalesce(ads.c.ads_conversions, 0).label("ads_conversions"),
        )
        .outerjoin(daily, daily.c.location_id == Location.id)
        .outerjoin(ads, ads.c.location_id == Location.id)
        .filter(Location.tenant_id == tenant_id, Location.is_active.is_(True))
        .all()
    )

    performances = []
    for row in rows:
        sessions = _decimal(row.sessions)
        conversions = _decimal(row.daily_conversions) + _decimal(row.ads_conversions)
        revenue = _decimal(row.revenue)
        spend = _decimal(row.spend)
        performances.append(
            {
                "location_id": row.location_id,
                "location_name": row.location_name,
                "sessions": sessions,
                "conversions": conversions,
                "conversion_rate": _ratio(conversions, sessions),
                "roas": _ratio(revenue, spend),
            }
        )
    return performances


def _generate_location_insights(
    db: Session,
    tenant_id: UUID,
    start_date: Optional[date],
    end_date: Optional[date],
    requested_location_id: Optional[UUID],
) -> list[dict[str, Any]]:
    if requested_location_id is not None:
        return []

    performances = [
        item for item in _location_performance(db, tenant_id, start_date, end_date) if item["sessions"] > ZERO
    ]
    if len(performances) < 2:
        return []

    best = max(performances, key=lambda item: (item["roas"], item["conversion_rate"]))
    avg_conversion_rate = sum((item["conversion_rate"] for item in performances), ZERO) / Decimal(len(performances))
    avg_roas = sum((item["roas"] for item in performances), ZERO) / Decimal(len(performances))
    underperformers = [
        item
        for item in performances
        if item["conversion_rate"] < avg_conversion_rate * Decimal("0.70") or item["roas"] < avg_roas * Decimal("0.70")
    ]
    worst = min(underperformers, key=lambda item: (item["roas"], item["conversion_rate"])) if underperformers else None

    insights = [
        _insight(
            title="Best performing location identified",
            description=(
                f"{best['location_name']} has the strongest location performance with "
                f"ROAS {best['roas']:.2f} and conversion rate {best['conversion_rate']:.2%}."
            ),
            recommendation="Replicate this location's acquisition and conversion strategy.",
            priority="medium",
            category="opportunity",
            location_id=best["location_id"],
        )
    ]

    if worst is not None:
        insights.append(
            _insight(
                title="Underperforming location needs optimization",
                description=(
                    f"{worst['location_name']} is below the tenant average with "
                    f"ROAS {worst['roas']:.2f} and conversion rate {worst['conversion_rate']:.2%}."
                ),
                recommendation="Audit traffic quality, offers, landing pages and local presence.",
                priority="high",
                category="optimization",
                location_id=worst["location_id"],
            )
        )

    return insights


def generate_rule_based_insights(
    db: Session,
    tenant_id: UUID,
    location_id: Optional[UUID] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> list[dict[str, Any]]:
    max_date = _max_metric_date(db, tenant_id, location_id, end_date)
    if max_date is None:
        return []

    current_end = end_date or max_date
    current_start = max(start_date, current_end - timedelta(days=6)) if start_date else current_end - timedelta(days=6)
    previous_end = current_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=6)

    insights = _generate_period_insights(db, tenant_id, location_id, current_start, current_end, previous_start, previous_end)
    insights.extend(_generate_location_insights(db, tenant_id, start_date, end_date, location_id))
    return insights


def generate_ai_insights(rule_based_insights: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rule_based_insights:
        return []
    if not settings.OPENAI_API_KEY:
        return rule_based_insights

    try:
        from openai import OpenAI
    except ImportError:
        return rule_based_insights

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    prompt = (
        "Transform these detected marketing anomalies into clear business insights. "
        "Return strict JSON only, as an object with an insights array. Each object in insights must contain exactly: "
        "title, description, recommendation, priority, category. Keep the same category and priority unless clearer "
        "business wording is needed. Do not add markdown."
    )
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(rule_based_insights, default=str)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        content = response.choices[0].message.content or "{}"
        payload = json.loads(content)
    except Exception:
        return rule_based_insights
    enriched = payload.get("insights", []) if isinstance(payload, dict) else payload
    if not isinstance(enriched, list):
        return rule_based_insights

    merged: list[dict[str, Any]] = []
    for index, original in enumerate(rule_based_insights):
        item = enriched[index] if index < len(enriched) and isinstance(enriched[index], dict) else {}
        merged.append(
            {
                **original,
                "title": item.get("title") or original["title"],
                "description": item.get("description") or original["description"],
                "recommendation": item.get("recommendation") or original["recommendation"],
                "priority": item.get("priority") or original["priority"],
                "category": item.get("category") or original["category"],
                "generated_by": "ai",
            }
        )
    return merged


def save_insights(db: Session, tenant_id: UUID, insights: list[dict[str, Any]]) -> list[Insight]:
    saved: list[Insight] = []
    today_start = datetime.combine(date.today(), time.min)
    tomorrow_start = today_start + timedelta(days=1)

    for item in insights:
        duplicate = (
            db.query(Insight.id)
            .filter(
                Insight.tenant_id == tenant_id,
                Insight.location_id == item.get("location_id"),
                Insight.category == item.get("category"),
                Insight.title == item["title"],
                Insight.created_at >= today_start,
                Insight.created_at < tomorrow_start,
            )
            .first()
        )
        if duplicate is not None:
            continue

        insight = Insight(
            tenant_id=tenant_id,
            location_id=item.get("location_id"),
            title=item["title"],
            description=item["description"],
            recommendation=item.get("recommendation"),
            priority=item.get("priority", "medium"),
            category=item.get("category"),
            status=item.get("status", "open"),
            generated_by=item.get("generated_by", "rules"),
        )
        db.add(insight)
        saved.append(insight)

    db.commit()
    for insight in saved:
        db.refresh(insight)
    return saved


def generate_insights(
    db: Session,
    tenant_id: UUID,
    location_id: Optional[UUID] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    use_ai: bool = True,
) -> list[Insight]:
    rule_based = generate_rule_based_insights(db, tenant_id, location_id, start_date, end_date)
    if use_ai and settings.OPENAI_API_KEY:
        generated = generate_ai_insights(rule_based)
    else:
        generated = rule_based
    return save_insights(db, tenant_id, generated)


def update_insight_status(db: Session, tenant_id: UUID, insight_id: UUID, status: str) -> Optional[Insight]:
    if status not in ALLOWED_STATUSES:
        raise ValueError("invalid insight status")

    insight = db.query(Insight).filter(Insight.tenant_id == tenant_id, Insight.id == insight_id).first()
    if insight is None:
        return None

    insight.status = status
    db.commit()
    db.refresh(insight)
    return insight


def list_insights(
    db: Session,
    tenant_id: UUID,
    location_id: Optional[UUID] = None,
    status: Optional[str] = None,
    limit: int = 100,
) -> list[Insight]:
    query = db.query(Insight).filter(Insight.tenant_id == tenant_id)
    if location_id is not None:
        query = query.filter(Insight.location_id == location_id)
    if status is not None:
        query = query.filter(Insight.status == status)
    return query.order_by(Insight.created_at.desc()).limit(limit).all()
