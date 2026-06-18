from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import AdsMetric, DailyMetric, Location


ZERO = Decimal("0")


def _decimal(value: Any) -> Decimal:
    return Decimal(value or 0)


def _ratio(numerator: Any, denominator: Any) -> Decimal:
    denominator_decimal = _decimal(denominator)
    if denominator_decimal == ZERO:
        return ZERO
    return _decimal(numerator) / denominator_decimal


def _money(value: Any) -> str:
    return str(_decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _rate(value: Any) -> str:
    return str(_decimal(value).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def _percent_change(current: Decimal, previous: Decimal) -> Optional[Decimal]:
    if previous == ZERO:
        return None
    return (current - previous) / previous


def _trend_label(change: Optional[Decimal]) -> str:
    if change is None:
        return "insufficient prior data"
    if change >= Decimal("0.10"):
        return f"up {change:.1%}"
    if change <= Decimal("-0.10"):
        return f"down {abs(change):.1%}"
    return f"stable ({change:.1%})"


def _connected_platforms(location: Location, has_ads: bool) -> list[str]:
    platforms = []
    if location.ga4_property_id:
        platforms.append("Google Analytics 4")
    if location.search_console_site_url:
        platforms.append("Google Search Console")
    if has_ads or location.google_ads_customer_id:
        platforms.append("Google Ads")
    if location.meta_account_id:
        platforms.append("Meta Ads")
    if location.google_business_profile_id:
        platforms.append("Google Business Profile")
    return platforms or ["Website analytics not connected"]


def _latest_connected_location(db: Session, tenant_id: UUID) -> Optional[Location]:
    latest_sync = (
        db.query(
            DailyMetric.location_id.label("location_id"),
            func.max(DailyMetric.date).label("last_sync_date"),
        )
        .filter(DailyMetric.tenant_id == tenant_id, DailyMetric.source == "ga4")
        .group_by(DailyMetric.location_id)
        .subquery()
    )
    return (
        db.query(Location)
        .outerjoin(latest_sync, latest_sync.c.location_id == Location.id)
        .filter(
            Location.tenant_id == tenant_id,
            Location.is_active.is_(True),
            Location.ga4_property_id.isnot(None),
        )
        .order_by(latest_sync.c.last_sync_date.desc().nullslast(), Location.updated_at.desc())
        .first()
    )


def _metric_bounds(db: Session, tenant_id: UUID, location_id: UUID) -> tuple[Optional[date], Optional[date]]:
    return (
        db.query(func.min(DailyMetric.date), func.max(DailyMetric.date))
        .filter(DailyMetric.tenant_id == tenant_id, DailyMetric.location_id == location_id)
        .first()
    )


def _aggregate_location(
    db: Session,
    tenant_id: UUID,
    location_id: UUID,
    start_date: Optional[date],
    end_date: Optional[date],
) -> dict[str, Decimal]:
    daily_filters = [DailyMetric.tenant_id == tenant_id, DailyMetric.location_id == location_id]
    ads_filters = [AdsMetric.tenant_id == tenant_id, AdsMetric.location_id == location_id]
    if start_date:
        daily_filters.append(DailyMetric.date >= start_date)
        ads_filters.append(AdsMetric.date >= start_date)
    if end_date:
        daily_filters.append(DailyMetric.date <= end_date)
        ads_filters.append(AdsMetric.date <= end_date)

    daily = (
        db.query(
            func.coalesce(func.sum(DailyMetric.sessions), 0),
            func.coalesce(func.sum(DailyMetric.users), 0),
            func.coalesce(func.sum(DailyMetric.conversions), 0),
            func.coalesce(func.sum(DailyMetric.revenue), 0),
        )
        .filter(*daily_filters)
        .first()
    )
    spend = db.query(func.coalesce(func.sum(AdsMetric.spend), 0)).filter(*ads_filters).scalar() or 0
    conversions = _decimal(daily[2])
    sessions = _decimal(daily[0])
    spend_decimal = _decimal(spend)
    revenue = _decimal(daily[3])
    return {
        "sessions": sessions,
        "users": _decimal(daily[1]),
        "conversions": conversions,
        "revenue": revenue,
        "spend": spend_decimal,
        "cpa": _ratio(spend_decimal, conversions),
        "roas": _ratio(revenue, spend_decimal),
        "conversion_rate": _ratio(conversions, sessions),
    }


def _period_sessions(
    db: Session,
    tenant_id: UUID,
    location_id: UUID,
    start_date: date,
    end_date: date,
) -> Decimal:
    return _decimal(
        db.query(func.coalesce(func.sum(DailyMetric.sessions), 0))
        .filter(
            DailyMetric.tenant_id == tenant_id,
            DailyMetric.location_id == location_id,
            DailyMetric.date >= start_date,
            DailyMetric.date <= end_date,
        )
        .scalar()
    )


def _location_benchmarks(db: Session, tenant_id: UUID, start_date: Optional[date], end_date: Optional[date]) -> list[dict[str, Any]]:
    daily_filters = [DailyMetric.tenant_id == tenant_id]
    ads_filters = [AdsMetric.tenant_id == tenant_id]
    if start_date:
        daily_filters.append(DailyMetric.date >= start_date)
        ads_filters.append(AdsMetric.date >= start_date)
    if end_date:
        daily_filters.append(DailyMetric.date <= end_date)
        ads_filters.append(AdsMetric.date <= end_date)

    daily = (
        db.query(
            DailyMetric.location_id.label("location_id"),
            func.coalesce(func.sum(DailyMetric.sessions), 0).label("sessions"),
            func.coalesce(func.sum(DailyMetric.users), 0).label("users"),
            func.coalesce(func.sum(DailyMetric.conversions), 0).label("conversions"),
            func.coalesce(func.sum(DailyMetric.revenue), 0).label("revenue"),
        )
        .filter(*daily_filters)
        .group_by(DailyMetric.location_id)
        .subquery()
    )
    ads = (
        db.query(
            AdsMetric.location_id.label("location_id"),
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
        )
        .filter(*ads_filters)
        .group_by(AdsMetric.location_id)
        .subquery()
    )
    rows = (
        db.query(
            Location.id,
            Location.name,
            Location.city,
            Location.country,
            func.coalesce(daily.c.sessions, 0).label("sessions"),
            func.coalesce(daily.c.users, 0).label("users"),
            func.coalesce(daily.c.conversions, 0).label("conversions"),
            func.coalesce(daily.c.revenue, 0).label("revenue"),
            func.coalesce(ads.c.spend, 0).label("spend"),
        )
        .outerjoin(daily, daily.c.location_id == Location.id)
        .outerjoin(ads, ads.c.location_id == Location.id)
        .filter(Location.tenant_id == tenant_id, Location.is_active.is_(True))
        .all()
    )

    benchmarks = []
    for row in rows:
        sessions = _decimal(row.sessions)
        conversions = _decimal(row.conversions)
        revenue = _decimal(row.revenue)
        spend = _decimal(row.spend)
        benchmarks.append(
            {
                "location_id": str(row.id),
                "location_name": row.name,
                "market": ", ".join(item for item in [row.city, row.country] if item) or "Unassigned",
                "sessions": int(sessions),
                "users": int(_decimal(row.users)),
                "conversions": int(conversions),
                "revenue": _money(revenue),
                "spend": _money(spend),
                "conversion_rate": _rate(_ratio(conversions, sessions)),
                "cpa": _money(_ratio(spend, conversions)),
                "roas": _rate(_ratio(revenue, spend)),
                "score": _ratio(conversions, sessions) + (_ratio(revenue, spend) / Decimal("10")),
            }
        )
    return benchmarks


def _best_and_worst(benchmarks: list[dict[str, Any]]) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
    active = [item for item in benchmarks if item["sessions"] > 0]
    if not active:
        return None, None
    return max(active, key=lambda item: item["score"]), min(active, key=lambda item: item["score"])


def generate_strategic_analysis(db: Session, tenant_id: UUID) -> dict[str, Any]:
    location = _latest_connected_location(db, tenant_id)
    if location is None:
        return {
            "latest_connected_website_overview": {
                "status": "no_connected_website",
                "message": "No GA4-connected website/location is available yet.",
            },
            "executive_summary": {},
            "traffic_analysis": {},
            "conversion_analysis": {},
            "revenue_analysis": {},
            "location_insights": [],
            "recommendations": [],
            "automation_opportunities": [],
            "predictive_insights": {},
            "action_plan": {},
        }

    first_date, last_date = _metric_bounds(db, tenant_id, location.id)
    period_start = first_date
    period_end = last_date
    metrics = _aggregate_location(db, tenant_id, location.id, period_start, period_end)
    has_ads = metrics["spend"] > ZERO
    benchmarks = _location_benchmarks(db, tenant_id, period_start, period_end)
    best_location, worst_location = _best_and_worst(benchmarks)

    traffic_change = None
    if last_date is not None:
        current_start = last_date - timedelta(days=6)
        previous_start = last_date - timedelta(days=13)
        previous_end = last_date - timedelta(days=7)
        traffic_change = _percent_change(
            _period_sessions(db, tenant_id, location.id, current_start, last_date),
            _period_sessions(db, tenant_id, location.id, previous_start, previous_end),
        )

    best_channel = "GA4 website traffic"
    if has_ads and metrics["roas"] >= Decimal("2.5"):
        best_channel = "Paid acquisition with positive ROAS"
    elif location.ga4_property_id:
        best_channel = "GA4 organic/direct traffic mix; channel-level import pending"

    overview = {
        "website_name": location.name,
        "domain_url": location.website,
        "connected_platforms": _connected_platforms(location, has_ads),
        "last_sync_date": last_date.isoformat() if last_date else None,
        "total_sessions": int(metrics["sessions"]),
        "total_users": int(metrics["users"]),
        "total_conversions": int(metrics["conversions"]),
        "total_revenue": _money(metrics["revenue"]),
        "total_spend": _money(metrics["spend"]),
        "average_cpa": _money(metrics["cpa"]),
        "average_roas": _rate(metrics["roas"]),
        "average_conversion_rate": _rate(metrics["conversion_rate"]),
        "traffic_trend": _trend_label(traffic_change),
        "best_acquisition_channel": best_channel,
        "best_performing_location": best_location["location_name"] if best_location else location.name,
        "worst_performing_location": worst_location["location_name"] if worst_location else location.name,
    }

    conversion_rate = metrics["conversion_rate"]
    roas = metrics["roas"]
    cpa = metrics["cpa"]
    revenue = metrics["revenue"]
    conversions = metrics["conversions"]
    sessions = metrics["sessions"]
    projected_conversion_lift = (conversions * Decimal("0.12")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    projected_revenue_lift = revenue * Decimal("0.12")

    anomalies = []
    if traffic_change is not None and traffic_change <= Decimal("-0.10"):
        anomalies.append("Traffic declined more than 10% versus the prior comparable 7-day window.")
    if conversion_rate < Decimal("0.02") and sessions > 100:
        anomalies.append("Conversion rate is below a 2% operating threshold despite measurable traffic.")
    if has_ads and roas < Decimal("2.0"):
        anomalies.append("Paid efficiency is below scale threshold; ROAS is under 2.0x.")
    if not anomalies:
        anomalies.append("No critical anomaly detected in the synced KPI window.")

    location_insights = []
    for item in sorted(benchmarks, key=lambda value: value["score"], reverse=True):
        status = "best performer" if best_location and item["location_id"] == best_location["location_id"] else "underperformer" if worst_location and item["location_id"] == worst_location["location_id"] else "stable"
        location_insights.append(
            {
                "location_id": item["location_id"],
                "location_name": item["location_name"],
                "market": item["market"],
                "status": status,
                "sessions": item["sessions"],
                "conversions": item["conversions"],
                "conversion_rate": item["conversion_rate"],
                "revenue": item["revenue"],
                "spend": item["spend"],
                "cpa": item["cpa"],
                "roas": item["roas"],
                "observation": (
                    "Use this location as the operating benchmark."
                    if status == "best performer"
                    else "Prioritize funnel and local acquisition diagnostics."
                    if status == "underperformer"
                    else "Maintain monitoring and compare against top-quartile playbooks."
                ),
            }
        )

    return {
        "latest_connected_website_overview": overview,
        "executive_summary": {
            "overall_business_health": "profitable and scalable" if (not has_ads or roas >= Decimal("3.0")) and conversion_rate >= Decimal("0.02") else "requires focused optimization before aggressive scaling",
            "strongest_kpi": "Revenue capture" if revenue > ZERO else "Traffic volume",
            "weakest_kpi": "Paid media efficiency unavailable" if not has_ads else "CPA efficiency" if cpa > Decimal("50") else "Conversion consistency",
            "growth_momentum": _trend_label(traffic_change),
            "profitability_status": "Positive revenue with limited paid-spend risk" if not has_ads else f"ROAS at {roas:.2f}x with CPA at {cpa:.2f}",
            "anomalies": anomalies,
        },
        "traffic_analysis": {
            "traffic_trend": _trend_label(traffic_change),
            "user_acquisition": f"{int(metrics['users'])} users from {int(sessions)} sessions in the synced window.",
            "engagement_signal": "Healthy repeat/session depth is likely" if sessions > metrics["users"] else "Audience depth is thin; improve retargeting and return visits.",
            "growth_opportunities": [
                "Import GA4 channel dimensions next to separate organic, paid, referral and direct contribution.",
                "Scale content clusters around the highest converting location-market pages.",
            ],
        },
        "conversion_analysis": {
            "conversion_rate": _rate(conversion_rate),
            "conversion_quality": "above baseline" if conversion_rate >= Decimal("0.03") else "below enterprise benchmark",
            "high_performing_locations": [best_location["location_name"]] if best_location else [],
            "low_performing_locations": [worst_location["location_name"]] if worst_location else [],
            "funnel_risks": [
                "Intent mismatch likely if high traffic persists with low conversion rate.",
                "Location pages should be audited for offer clarity, form friction and trust proof.",
            ],
        },
        "revenue_analysis": {
            "profitability": "strong" if not has_ads or roas >= Decimal("3.0") else "constrained",
            "roas_quality": _rate(roas),
            "cpa_efficiency": _money(cpa),
            "overspending_risks": [] if not has_ads else ["Reduce budget on segments that sit below blended ROAS until landing-page conversion improves."],
            "scaling_opportunities": [
                "Shift incremental budget toward the best-performing location pattern.",
                "Use conversion-rate uplift before media expansion to compound ROAS.",
            ],
        },
        "location_insights": location_insights,
        "recommendations": [
            {"priority": "P1", "area": "CRO", "recommendation": "Audit and simplify the conversion path on the connected website.", "why_it_matters": "Every 10% conversion-rate lift compounds existing traffic without requiring more spend."},
            {"priority": "P1", "area": "Local SEO", "recommendation": "Replicate metadata, internal links and proof elements from the best-performing location to weaker markets.", "why_it_matters": "Location variance is the fastest lever in multi-site growth."},
            {"priority": "P2", "area": "Google Ads", "recommendation": "Hold scale until GA4 channel and campaign dimensions are imported and mapped to revenue.", "why_it_matters": "Budget should only scale against provable ROAS and CPA thresholds."},
            {"priority": "P2", "area": "Landing pages", "recommendation": "Create location-specific landing pages for underperforming markets with stronger local intent signals.", "why_it_matters": "Local relevance improves both paid quality and organic conversion."},
            {"priority": "P3", "area": "Retargeting", "recommendation": "Build audiences for high-intent non-converters and route them into segmented follow-up.", "why_it_matters": "Retargeting converts latent demand at a lower marginal CPA."},
        ],
        "automation_opportunities": [
            {"automation": "Abandoned lead workflow", "impact": "Recover form starters and high-intent visitors who did not convert."},
            {"automation": "AI lead qualification", "impact": "Prioritize sales follow-up by source, location and conversion intent."},
            {"automation": "Sales alerts", "impact": "Notify teams when a location crosses anomaly thresholds for traffic or conversion decline."},
            {"automation": "Local review automation", "impact": "Improve trust signals for underperforming local markets."},
            {"automation": "Lifecycle reactivation", "impact": "Re-engage old leads with location-specific offers and proof."},
        ],
        "predictive_insights": {
            "growth_potential": "medium-high" if conversion_rate >= Decimal("0.02") else "medium with CRO dependency",
            "projected_conversions": int(conversions + projected_conversion_lift),
            "projected_revenue_impact": _money(projected_revenue_lift),
            "expected_roas_improvement": "10-18% if conversion uplift is captured before paid scale",
        },
        "action_plan": {
            "immediate_actions_7_days": [
                "Validate latest GA4 sync quality and channel availability.",
                "Audit the worst-performing location page against the best-performing location.",
                "Define CPA and ROAS guardrails before scaling budget.",
            ],
            "mid_term_actions_30_days": [
                "Launch CRO tests on primary CTAs, forms and proof blocks.",
                "Create local SEO playbooks for top and bottom quartile markets.",
                "Deploy retargeting and abandoned-lead workflows.",
            ],
            "strategic_actions_90_days": [
                "Build a multi-location benchmark model by market, channel and conversion intent.",
                "Connect paid campaign dimensions to revenue and lead quality.",
                "Automate anomaly detection and sales alerts across every active location.",
            ],
        },
    }
