from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from google.auth.transport.requests import AuthorizedSession
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AdsMetric, Location
from app.services.google_ga4_service import refresh_google_credentials


def _clean_customer_id(customer_id: str | None) -> str:
    return "".join(character for character in (customer_id or "") if character.isdigit())


def _decimal_micros(value: Any) -> Decimal:
    return Decimal(str(value or 0)) / Decimal("1000000")


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value or 0))


def _ratio(numerator: Decimal | int | float, denominator: Decimal | int | float) -> Decimal:
    denominator_decimal = _decimal(denominator)
    if denominator_decimal == 0:
        return Decimal("0")
    return _decimal(numerator) / denominator_decimal


def _google_ads_headers() -> dict[str, str]:
    if not settings.GOOGLE_ADS_DEVELOPER_TOKEN:
        raise ValueError("GOOGLE_ADS_DEVELOPER_TOKEN is not configured.")

    headers = {
        "developer-token": settings.GOOGLE_ADS_DEVELOPER_TOKEN,
        "Content-Type": "application/json",
    }
    login_customer_id = _clean_customer_id(settings.GOOGLE_ADS_LOGIN_CUSTOMER_ID)
    if login_customer_id:
        headers["login-customer-id"] = login_customer_id
    return headers


def _extract_campaign_metric(row: dict[str, Any]) -> dict[str, Any]:
    campaign = row.get("campaign", {})
    metrics = row.get("metrics", {})
    segments = row.get("segments", {})
    spend = _decimal_micros(metrics.get("costMicros"))
    conversions = _decimal(metrics.get("conversions"))
    conversion_value = _decimal(metrics.get("conversionsValue"))
    clicks = int(metrics.get("clicks") or 0)
    impressions = int(metrics.get("impressions") or 0)

    return {
        "date": date.fromisoformat(segments["date"]),
        "campaign_name": campaign.get("name") or "Unassigned campaign",
        "impressions": impressions,
        "clicks": clicks,
        "spend": spend,
        "conversions": int(conversions),
        "cpa": _ratio(spend, conversions),
        "roas": _ratio(conversion_value, spend),
    }


def fetch_google_ads_campaign_metrics(
    db: Session,
    tenant_id: UUID,
    customer_id: str,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    clean_customer_id = _clean_customer_id(customer_id)
    if not clean_customer_id:
        raise ValueError("Google Ads customer ID is missing.")

    credentials = refresh_google_credentials(db, tenant_id)
    session = AuthorizedSession(credentials)
    url = (
        f"https://googleads.googleapis.com/{settings.GOOGLE_ADS_API_VERSION}/"
        f"customers/{clean_customer_id}/googleAds:searchStream"
    )
    query = f"""
        SELECT
          segments.date,
          campaign.id,
          campaign.name,
          metrics.impressions,
          metrics.clicks,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value
        FROM campaign
        WHERE segments.date BETWEEN '{start_date.isoformat()}' AND '{end_date.isoformat()}'
          AND campaign.status != 'REMOVED'
        ORDER BY segments.date ASC
    """
    response = session.post(url, headers=_google_ads_headers(), json={"query": query})
    if response.status_code >= 400:
        try:
            message = response.json().get("error", {}).get("message") or response.text
        except ValueError:
            message = response.text
        raise ValueError(f"Google Ads API request failed: {message}")

    metrics: list[dict[str, Any]] = []
    for chunk in response.json():
        for row in chunk.get("results", []):
            metrics.append(_extract_campaign_metric(row))
    return metrics


def sync_google_ads_metrics(db: Session, tenant_id: UUID, location_id: UUID, days: int = 30) -> int:
    location = (
        db.query(Location)
        .filter(Location.tenant_id == tenant_id, Location.id == location_id, Location.is_active.is_(True))
        .first()
    )
    if location is None:
        raise ValueError("location not found")
    if not location.google_ads_customer_id:
        raise ValueError("Location is not connected to a Google Ads customer.")

    days = max(1, min(days, 365))
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    rows = fetch_google_ads_campaign_metrics(db, tenant_id, location.google_ads_customer_id, start_date, end_date)

    db.query(AdsMetric).filter(
        AdsMetric.tenant_id == tenant_id,
        AdsMetric.location_id == location_id,
        AdsMetric.platform == "google_ads",
        AdsMetric.date >= start_date,
        AdsMetric.date <= end_date,
    ).delete(synchronize_session=False)

    for row in rows:
        db.add(
            AdsMetric(
                tenant_id=tenant_id,
                location_id=location_id,
                date=row["date"],
                platform="google_ads",
                campaign_name=row["campaign_name"],
                impressions=row["impressions"],
                clicks=row["clicks"],
                spend=row["spend"],
                conversions=row["conversions"],
                cpa=row["cpa"],
                roas=row["roas"],
            )
        )

    db.commit()
    return len(rows)
