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
from app.services.google_ga4_service import (
    _run_ga4_report,
    _run_search_console_query,
    refresh_google_credentials,
)

try:
    from googleapiclient.discovery import build
except ImportError:  # pragma: no cover - optional until Google integrations are installed.
    build = None  # type: ignore[assignment]


ALLOWED_STATUSES = {"open", "in_progress", "resolved", "dismissed"}
ZERO = Decimal("0")
INSIGHT_WINDOW_DAYS = 28
MIN_SEGMENT_SESSIONS = Decimal("20")
MIN_SEARCH_IMPRESSIONS = Decimal("100")

CATEGORY_KEYWORDS = {
    "economie": ["economie", "eco", "business", "finance", "marche", "bourse", "emploi", "inflation", "budget"],
    "politique": ["politique", "gouvernement", "parlement", "election", "ministre", "parti"],
    "sport": ["sport", "football", "match", "ligue", "coupe", "mercato"],
    "societe": ["societe", "social", "education", "sante", "justice", "faits-divers"],
    "culture": ["culture", "cinema", "musique", "livre", "festival"],
    "technologie": ["tech", "technologie", "digital", "ia", "startup", "internet"],
}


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


def _pct(value: Optional[Decimal]) -> str:
    if value is None:
        return "n/a"
    return f"{value:.1%}"


def _int_decimal(value: Decimal) -> int:
    return int(value.quantize(Decimal("1")))


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _path_without_query(value: Any) -> str:
    return _clean_text(value).split("?", 1)[0].lower()


def _content_category(*values: Any) -> str:
    haystack = " ".join(_clean_text(value).lower() for value in values)
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in haystack for keyword in keywords):
            return category
    path = _path_without_query(values[0] if values else "")
    parts = [part for part in path.split("/") if part]
    return parts[0] if parts else "general"


def _title_bucket(title: Any) -> str:
    length = len(_clean_text(title))
    if length == 0:
        return "title_missing"
    if length <= 40:
        return "title_40_or_less"
    if length <= 65:
        return "title_41_to_65"
    return "title_over_65"


def _sum_rows(rows: list[dict[str, Any]], metric: str) -> Decimal:
    return sum((_decimal(row.get(metric)) for row in rows), ZERO)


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

    return insights


def _latest_full_google_location(db: Session, tenant_id: UUID, location_id: Optional[UUID]) -> Optional[Location]:
    query = db.query(Location).filter(
        Location.tenant_id == tenant_id,
        Location.is_active.is_(True),
        Location.ga4_property_id.isnot(None),
        Location.search_console_site_url.isnot(None),
    )
    if location_id is not None:
        query = query.filter(Location.id == location_id)
    return query.order_by(Location.updated_at.desc()).first()


def _segment_ga4_pages(rows: list[dict[str, Any]]) -> dict[tuple[str, str, str], dict[str, Any]]:
    segments: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows:
        channel = _clean_text(row.get("sessionDefaultChannelGroup")) or "Unassigned"
        path = _path_without_query(row.get("pagePathPlusQueryString"))
        title = _clean_text(row.get("pageTitle"))
        category = _content_category(path, title)
        title_bucket = _title_bucket(title)
        key = (channel, category, title_bucket)
        segment = segments.setdefault(
            key,
            {
                "channel": channel,
                "category": category,
                "title_bucket": title_bucket,
                "sessions": ZERO,
                "pageviews": ZERO,
                "active_users": ZERO,
                "engagement_rate_weight": ZERO,
                "duration_weight": ZERO,
                "top_pages": [],
            },
        )
        sessions = _decimal(row.get("sessions"))
        segment["sessions"] += sessions
        segment["pageviews"] += _decimal(row.get("screenPageViews"))
        segment["active_users"] += _decimal(row.get("activeUsers"))
        segment["engagement_rate_weight"] += _decimal(row.get("engagementRate")) * sessions
        segment["duration_weight"] += _decimal(row.get("averageSessionDuration")) * sessions
        segment["top_pages"].append(
            {
                "path": path or "/",
                "title": title or "Untitled",
                "sessions": sessions,
                "pageviews": _decimal(row.get("screenPageViews")),
            }
        )
    return segments


def _segment_search_console(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    segments: dict[str, dict[str, Any]] = {}
    for row in rows:
        page = _clean_text(row.get("page"))
        query = _clean_text(row.get("query"))
        category = _content_category(page, query)
        segment = segments.setdefault(
            category,
            {
                "category": category,
                "clicks": ZERO,
                "impressions": ZERO,
                "position_weight": ZERO,
                "queries": [],
                "pages": [],
            },
        )
        clicks = _decimal(row.get("clicks"))
        impressions = _decimal(row.get("impressions"))
        segment["clicks"] += clicks
        segment["impressions"] += impressions
        segment["position_weight"] += _decimal(row.get("position")) * impressions
        segment["queries"].append({"query": query, "clicks": clicks, "impressions": impressions, "ctr": _decimal(row.get("ctr"))})
        segment["pages"].append({"page": page, "clicks": clicks, "impressions": impressions, "ctr": _decimal(row.get("ctr"))})
    return segments


def _top_items(items: list[dict[str, Any]], metric: str, label: str, limit: int = 3) -> str:
    top = sorted(items, key=lambda item: item.get(metric, ZERO), reverse=True)[:limit]
    return "; ".join(f"{item.get(label) or 'n/a'} ({_int_decimal(_decimal(item.get(metric)))})" for item in top)


def _segment_recommendation(segment: dict[str, Any], search_segment: Optional[dict[str, Any]], change: Decimal) -> str:
    top_pages = _top_items(segment["top_pages"], "sessions", "path")
    title_bucket = segment["title_bucket"]
    title_action = {
        "title_40_or_less": "Tester des titres 50-60 caracteres avec un angle plus explicite et le mot-cle principal en debut de titre.",
        "title_41_to_65": "Conserver la longueur des titres mais renforcer l'intention: chiffre, entite, date ou consequence concrete.",
        "title_over_65": "Raccourcir les titres au-dessus de 65 caracteres pour limiter la troncature SEO et clarifier la promesse.",
        "title_missing": "Ajouter des titres de page descriptifs et uniques avant toute autre optimisation.",
    }.get(title_bucket, "Optimiser les titres de page autour de l'intention de recherche dominante.")

    search_context = ""
    if search_segment:
        ctr = _ratio(search_segment["clicks"], search_segment["impressions"])
        avg_position = _ratio(search_segment["position_weight"], search_segment["impressions"])
        top_queries = _top_items(search_segment["queries"], "impressions", "query")
        search_context = (
            f" Search Console: CTR {_pct(ctr)}, position moyenne {avg_position:.1f}, "
            f"requêtes prioritaires: {top_queries}."
        )

    return (
        f"Priorite 7 jours: isoler les pages suivantes ({top_pages}), reecrire 5 titres du segment, "
        f"mettre a jour les introductions pour repondre directement a l'intention, ajouter 3 liens internes depuis les pages fortes "
        f"vers cette categorie, puis republier avec suivi quotidien clicks/impressions/sessions. "
        f"Declencheur: baisse organique {_pct(change)} sur ce segment. {title_action}{search_context}"
    )


def _generate_operational_google_insights(
    db: Session,
    tenant_id: UUID,
    location_id: Optional[UUID],
    end_date: date,
) -> list[dict[str, Any]]:
    location = _latest_full_google_location(db, tenant_id, location_id)
    if location is None or build is None:
        return []

    current_end = end_date
    current_start = current_end - timedelta(days=INSIGHT_WINDOW_DAYS - 1)
    previous_end = current_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=INSIGHT_WINDOW_DAYS - 1)

    credentials = refresh_google_credentials(db, tenant_id)
    ga4_service = build("analyticsdata", "v1beta", credentials=credentials, cache_discovery=False)
    search_service = build("searchconsole", "v1", credentials=credentials, cache_discovery=False)

    page_dimensions = ["sessionDefaultChannelGroup", "pagePathPlusQueryString", "pageTitle"]
    page_metrics = ["sessions", "screenPageViews", "activeUsers", "engagementRate", "averageSessionDuration"]
    current_pages = _run_ga4_report(
        ga4_service,
        location.ga4_property_id,
        current_start,
        current_end,
        page_dimensions,
        page_metrics,
        limit=250,
        order_metric="sessions",
    )
    previous_pages = _run_ga4_report(
        ga4_service,
        location.ga4_property_id,
        previous_start,
        previous_end,
        page_dimensions,
        page_metrics,
        limit=250,
        order_metric="sessions",
    )
    current_segments = _segment_ga4_pages(current_pages)
    previous_segments = _segment_ga4_pages(previous_pages)

    current_search = _run_search_console_query(search_service, location.search_console_site_url, current_start, current_end, ["page", "query"], 250)
    previous_search = _run_search_console_query(search_service, location.search_console_site_url, previous_start, previous_end, ["page", "query"], 250)
    current_search_segments = _segment_search_console(current_search)
    previous_search_segments = _segment_search_console(previous_search)

    insights: list[dict[str, Any]] = []
    for key, current in current_segments.items():
        channel, category, title_bucket = key
        if channel.lower() != "organic search":
            continue
        previous = previous_segments.get(key)
        if previous is None or previous["sessions"] < MIN_SEGMENT_SESSIONS:
            continue
        sessions_change = _percent_change(current["sessions"], previous["sessions"])
        if sessions_change is None or sessions_change > Decimal("-0.12"):
            continue

        search_segment = current_search_segments.get(category)
        previous_search_segment = previous_search_segments.get(category)
        search_delta = None
        if search_segment and previous_search_segment and previous_search_segment["impressions"] >= MIN_SEARCH_IMPRESSIONS:
            search_delta = _percent_change(search_segment["clicks"], previous_search_segment["clicks"])

        current_engagement = _ratio(current["engagement_rate_weight"], current["sessions"])
        previous_engagement = _ratio(previous["engagement_rate_weight"], previous["sessions"])
        engagement_change = _percent_change(current_engagement, previous_engagement)
        description = (
            f"Organic Search sessions are down {_pct(abs(sessions_change))} on category '{category}' "
            f"for pages with {title_bucket.replace('_', ' ')}. Current period: {_int_decimal(current['sessions'])} sessions "
            f"vs {_int_decimal(previous['sessions'])} previously, {_int_decimal(current['pageviews'])} pageviews, "
            f"engagement rate {_pct(current_engagement)} ({_pct(engagement_change)} vs previous)."
        )
        if search_delta is not None and search_segment and previous_search_segment:
            description += (
                f" Search Console clicks changed {_pct(search_delta)} "
                f"({_int_decimal(search_segment['clicks'])} vs {_int_decimal(previous_search_segment['clicks'])}) "
                f"with {_int_decimal(search_segment['impressions'])} impressions."
            )

        priority = "high" if sessions_change <= Decimal("-0.18") else "medium"
        insights.append(
            _insight(
                title=f"Organic decline on {category} pages with {title_bucket.replace('_', ' ')}",
                description=description,
                recommendation=_segment_recommendation(current, search_segment, sessions_change),
                priority=priority,
                category=f"seo_{category}_{title_bucket}",
                location_id=location.id,
                generated_by="ga4_search_console_operational",
            )
        )

    for category, current in current_search_segments.items():
        previous = previous_search_segments.get(category)
        if previous is None or previous["impressions"] < MIN_SEARCH_IMPRESSIONS:
            continue
        clicks_change = _percent_change(current["clicks"], previous["clicks"])
        impressions_change = _percent_change(current["impressions"], previous["impressions"])
        current_ctr = _ratio(current["clicks"], current["impressions"])
        previous_ctr = _ratio(previous["clicks"], previous["impressions"])
        ctr_change = _percent_change(current_ctr, previous_ctr)
        if (clicks_change is None or clicks_change > Decimal("-0.12")) and (ctr_change is None or ctr_change > Decimal("-0.10")):
            continue
        top_queries = _top_items(current["queries"], "impressions", "query")
        top_pages = _top_items(current["pages"], "impressions", "page", limit=2)
        insights.append(
            _insight(
                title=f"Search demand issue detected in {category}",
                description=(
                    f"Search Console shows {category} clicks at {_int_decimal(current['clicks'])} vs "
                    f"{_int_decimal(previous['clicks'])} previously ({_pct(clicks_change)}), impressions at "
                    f"{_int_decimal(current['impressions'])} ({_pct(impressions_change)}), and CTR at {_pct(current_ctr)} "
                    f"({_pct(ctr_change)} vs previous). Queries: {top_queries}. Pages: {top_pages}."
                ),
                recommendation=(
                    "Action: split this category into query clusters, rewrite titles/meta descriptions for the top 3 high-impression queries, "
                    "add a summary answer block above the fold, refresh internal links from recent high-traffic articles, and monitor CTR plus position after 72h."
                ),
                priority="high" if clicks_change is not None and clicks_change <= Decimal("-0.18") else "medium",
                category=f"search_console_{category}",
                location_id=location.id,
                generated_by="ga4_search_console_operational",
            )
        )

    return sorted(insights, key=lambda item: (item["priority"] != "high", item["title"]))[:12]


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
    try:
        insights.extend(_generate_operational_google_insights(db, tenant_id, location_id, current_end))
    except ValueError:
        # Keep the saved insight queue available even if a live Google API slice fails.
        pass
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
