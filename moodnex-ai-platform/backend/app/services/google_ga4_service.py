from __future__ import annotations

import os
import hashlib
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from jose import JWTError, jwt
from oauthlib.oauth2 import OAuth2Error
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import ALGORITHM
from app.models import AdsMetric, ApiConnection, DailyMetric, Location


GA4_SCOPES = [
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/adwords",
]
OAUTH_STATE_EXPIRE_MINUTES = 15
OAUTH_PKCE_ENABLED = False
logger = logging.getLogger(__name__)
_exchanged_authorization_codes: set[str] = set()


class GoogleOAuthTokenExchangeError(ValueError):
    def __init__(self, error_type: str, description: str):
        self.error_type = error_type
        self.description = description
        super().__init__(f"{error_type}: {description}")


def _encrypt_token_placeholder(token: str | None) -> str | None:
    return token


def _decrypt_token_placeholder(token: str | None) -> str | None:
    return token


def _client_id_prefix() -> str:
    client_id = settings.GOOGLE_CLIENT_ID or ""
    return client_id[:12] if client_id else ""


def _code_hash(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _sanitize_oauth_error(value: str) -> str:
    sanitized = value
    if settings.GOOGLE_CLIENT_SECRET:
        sanitized = sanitized.replace(settings.GOOGLE_CLIENT_SECRET, "[REDACTED_CLIENT_SECRET]")
    sanitized = re.sub(r"(client_secret=)[^&\\s]+", r"\1[REDACTED_CLIENT_SECRET]", sanitized)
    sanitized = re.sub(r"(access_token=)[^&\\s]+", r"\1[REDACTED_ACCESS_TOKEN]", sanitized)
    sanitized = re.sub(r"(refresh_token=)[^&\\s]+", r"\1[REDACTED_REFRESH_TOKEN]", sanitized)
    return sanitized


def _google_http_error_message(exc: HttpError, default_message: str) -> str:
    try:
        payload = json.loads(exc.content.decode("utf-8"))
    except Exception:
        return _sanitize_oauth_error(str(exc))

    error = payload.get("error", {})
    message = error.get("message") or default_message
    activation_url = None
    for detail in error.get("details", []):
        metadata = detail.get("metadata", {})
        if metadata.get("activationUrl"):
            activation_url = metadata["activationUrl"]
            break
        for link in detail.get("links", []):
            if link.get("url"):
                activation_url = link["url"]
                break
        if activation_url:
            break

    if activation_url:
        message = f"{message} Enable it here: {activation_url}"

    return _sanitize_oauth_error(message)


def _google_client_config() -> dict[str, Any]:
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
        }
    }


def _require_google_settings() -> None:
    logger.info(
        "Google OAuth config check: client_id_configured=%s client_id_prefix=%s redirect_uri=%s scopes=%s pkce_enabled=%s",
        bool(settings.GOOGLE_CLIENT_ID),
        _client_id_prefix(),
        settings.GOOGLE_REDIRECT_URI,
        GA4_SCOPES,
        OAUTH_PKCE_ENABLED,
    )
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise ValueError("Google OAuth credentials are not configured")
    if settings.ENVIRONMENT == "development" and settings.GOOGLE_REDIRECT_URI.startswith("http://"):
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")


def _build_state(tenant_id: UUID, user_id: UUID) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=OAUTH_STATE_EXPIRE_MINUTES)
    return jwt.encode(
        {
            "tenant_id": str(tenant_id),
            "user_id": str(user_id),
            "purpose": "google_oauth",
            "exp": expires_at,
        },
        settings.JWT_SECRET,
        algorithm=ALGORITHM,
    )


def parse_google_oauth_state(state: str) -> dict[str, str]:
    try:
        payload = jwt.decode(state, settings.JWT_SECRET, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise ValueError("Invalid OAuth state") from exc

    if payload.get("purpose") != "google_oauth":
        raise ValueError("Invalid OAuth state")

    state_payload = {
        "tenant_id": payload["tenant_id"],
        "user_id": payload["user_id"],
    }
    logger.info("Google OAuth state decoded: %s", state_payload)
    return state_payload


def build_google_oauth_url(tenant_id: UUID, user_id: UUID) -> str:
    _require_google_settings()
    redirect_uri = settings.GOOGLE_REDIRECT_URI
    logger.info(
        "Building Google OAuth URL: tenant_id=%s user_id=%s client_id_prefix=%s redirect_uri=%s scopes=%s pkce_enabled=%s",
        tenant_id,
        user_id,
        _client_id_prefix(),
        redirect_uri,
        GA4_SCOPES,
        OAUTH_PKCE_ENABLED,
    )
    flow = Flow.from_client_config(
        _google_client_config(),
        scopes=GA4_SCOPES,
        redirect_uri=redirect_uri,
        autogenerate_code_verifier=OAUTH_PKCE_ENABLED,
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=_build_state(tenant_id, user_id),
    )
    return auth_url


def exchange_code_for_tokens(code: str, state: str) -> dict[str, Any]:
    _require_google_settings()
    redirect_uri = settings.GOOGLE_REDIRECT_URI
    hashed_code = _code_hash(code)
    logger.info(
        "Exchanging Google OAuth code: code_exists=%s code_hash_prefix=%s client_id_prefix=%s redirect_uri=%s pkce_enabled=%s",
        bool(code),
        hashed_code[:12],
        _client_id_prefix(),
        redirect_uri,
        OAUTH_PKCE_ENABLED,
    )
    if hashed_code in _exchanged_authorization_codes:
        logger.warning("Blocked duplicate Google OAuth code exchange: code_hash_prefix=%s", hashed_code[:12])
        raise GoogleOAuthTokenExchangeError(
            "duplicate_authorization_code",
            "This Google authorization code has already been processed. Restart the Google connection flow.",
        )

    _exchanged_authorization_codes.add(hashed_code)
    flow = Flow.from_client_config(
        _google_client_config(),
        scopes=GA4_SCOPES,
        redirect_uri=redirect_uri,
        state=state,
        autogenerate_code_verifier=OAUTH_PKCE_ENABLED,
    )
    try:
        flow.fetch_token(code=code)
    except OAuth2Error as exc:
        error_type = getattr(exc, "error", None) or type(exc).__name__
        description = _sanitize_oauth_error(getattr(exc, "description", None) or str(exc))
        logger.exception(
            "Google OAuth token exchange failed: error_type=%s description=%s redirect_uri=%s client_id_prefix=%s",
            error_type,
            description,
            redirect_uri,
            _client_id_prefix(),
        )
        raise GoogleOAuthTokenExchangeError(error_type, description) from exc
    except Exception as exc:
        description = _sanitize_oauth_error(str(exc))
        logger.exception(
            "Google OAuth token exchange failed: error_type=%s description=%s redirect_uri=%s client_id_prefix=%s",
            type(exc).__name__,
            description,
            redirect_uri,
            _client_id_prefix(),
        )
        raise GoogleOAuthTokenExchangeError(type(exc).__name__, description) from exc

    credentials = flow.credentials
    logger.info(
        "Google OAuth token exchange succeeded: refresh_token_received=%s scopes=%s expiry=%s",
        bool(credentials.refresh_token),
        credentials.scopes,
        credentials.expiry,
    )
    return {
        "access_token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "scopes": credentials.scopes,
        "expiry": credentials.expiry,
    }


def _get_google_connection(db: Session, tenant_id: UUID) -> Optional[ApiConnection]:
    return (
        db.query(ApiConnection)
        .filter(ApiConnection.tenant_id == tenant_id, ApiConnection.provider == "google")
        .order_by(ApiConnection.updated_at.desc())
        .first()
    )


def store_google_tokens(
    db: Session,
    tenant_id: UUID,
    tokens: dict[str, Any],
) -> ApiConnection:
    logger.info("Storing Google OAuth connection: tenant_id=%s access_token_received=%s refresh_token_received=%s", tenant_id, bool(tokens.get("access_token")), bool(tokens.get("refresh_token")))
    connection = _get_google_connection(db, tenant_id)
    if connection is None:
        connection = ApiConnection(tenant_id=tenant_id, provider="google")
        db.add(connection)

    connection.access_token_encrypted = _encrypt_token_placeholder(tokens.get("access_token"))
    if tokens.get("refresh_token"):
        connection.refresh_token_encrypted = _encrypt_token_placeholder(tokens.get("refresh_token"))
    connection.status = "connected"
    db.commit()
    db.refresh(connection)
    return connection


def refresh_google_credentials(db: Session, tenant_id: UUID) -> Credentials:
    _require_google_settings()
    connection = _get_google_connection(db, tenant_id)
    if connection is None or connection.status != "connected":
        raise ValueError("Google Analytics is not connected")

    refresh_token = _decrypt_token_placeholder(connection.refresh_token_encrypted)
    if not refresh_token:
        raise ValueError("Google refresh token is missing. Reconnect Google Analytics.")

    credentials = Credentials(
        token=_decrypt_token_placeholder(connection.access_token_encrypted),
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=GA4_SCOPES,
    )
    if not credentials.valid:
        credentials.refresh(Request())
        connection.access_token_encrypted = _encrypt_token_placeholder(credentials.token)
        db.commit()

    return credentials


def list_ga4_properties(db: Session, tenant_id: UUID) -> list[dict[str, str]]:
    credentials = refresh_google_credentials(db, tenant_id)
    service = build("analyticsadmin", "v1beta", credentials=credentials, cache_discovery=False)
    properties: list[dict[str, str]] = []

    page_token = None
    while True:
        list_params = {"pageSize": 200}
        if page_token:
            list_params["pageToken"] = page_token
        request = service.accountSummaries().list(**list_params)
        try:
            response = request.execute()
        except HttpError as exc:
            message = _google_http_error_message(exc, "Unable to list GA4 properties.")
            logger.exception("Google Analytics Admin API request failed: %s", message)
            raise ValueError(message) from exc
        for account in response.get("accountSummaries", []):
            account_name = account.get("displayName") or account.get("name") or "Google Analytics account"
            for property_summary in account.get("propertySummaries", []):
                properties.append(
                    {
                        "account_name": account_name,
                        "property_id": property_summary.get("property", ""),
                        "property_name": property_summary.get("displayName", ""),
                    }
                )
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return properties


def list_search_console_sites(db: Session, tenant_id: UUID) -> list[dict[str, str]]:
    credentials = refresh_google_credentials(db, tenant_id)
    service = build("searchconsole", "v1", credentials=credentials, cache_discovery=False)
    try:
        response = service.sites().list().execute()
    except HttpError as exc:
        message = _google_http_error_message(exc, "Unable to list Search Console sites.")
        logger.exception("Google Search Console API request failed: %s", message)
        raise ValueError(message) from exc

    return [
        {
            "site_url": item.get("siteUrl", ""),
            "permission_level": item.get("permissionLevel", ""),
        }
        for item in response.get("siteEntry", [])
    ]


def _latest_ga4_location(db: Session, tenant_id: UUID) -> Optional[Location]:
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


def _get_audited_location(db: Session, tenant_id: UUID, location_id: Optional[UUID]) -> Location:
    query = db.query(Location).filter(
        Location.tenant_id == tenant_id,
        Location.is_active.is_(True),
        Location.ga4_property_id.isnot(None),
    )
    if location_id is not None:
        query = query.filter(Location.id == location_id)
        location = query.first()
    else:
        location = _latest_ga4_location(db, tenant_id)

    if location is None:
        raise ValueError("No GA4-connected location found.")
    return location


def _run_ga4_report(
    service: Any,
    property_id: str,
    start_date: date,
    end_date: date,
    dimensions: list[str],
    metrics: list[str],
    limit: int = 10,
    dimension_filter: Optional[dict[str, Any]] = None,
    order_metric: Optional[str] = None,
) -> list[dict[str, Any]]:
    body: dict[str, Any] = {
        "dateRanges": [{"startDate": start_date.isoformat(), "endDate": end_date.isoformat()}],
        "dimensions": [{"name": dimension} for dimension in dimensions],
        "metrics": [{"name": metric} for metric in metrics],
        "limit": limit,
    }
    if dimension_filter:
        body["dimensionFilter"] = dimension_filter
    if order_metric:
        body["orderBys"] = [{"metric": {"metricName": order_metric}, "desc": True}]

    try:
        response = service.properties().runReport(property=property_id, body=body).execute()
    except HttpError as exc:
        message = _google_http_error_message(exc, "Unable to load GA4 audit report.")
        logger.exception("Google Analytics Data API request failed: %s", message)
        raise ValueError(message) from exc

    dimension_headers = [header["name"] for header in response.get("dimensionHeaders", [])]
    metric_headers = [header["name"] for header in response.get("metricHeaders", [])]
    rows = []
    for row in response.get("rows", []):
        item: dict[str, Any] = {}
        for index, value in enumerate(row.get("dimensionValues", [])):
            item[dimension_headers[index]] = value.get("value", "")
        for index, value in enumerate(row.get("metricValues", [])):
            item[metric_headers[index]] = value.get("value", "0")
        rows.append(item)
    return rows


def _first_report(
    service: Any,
    property_id: str,
    start_date: date,
    end_date: date,
    dimensions: list[str],
    metric_options: list[list[str]],
    limit: int,
    order_metric: Optional[str] = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    last_error = None
    for metrics in metric_options:
        try:
            return (
                _run_ga4_report(
                    service,
                    property_id,
                    start_date,
                    end_date,
                    dimensions,
                    metrics,
                    limit=limit,
                    order_metric=order_metric or metrics[0],
                ),
                metrics,
            )
        except ValueError as exc:
            last_error = exc
    if last_error is not None:
        raise last_error
    return [], []


def _number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value or 0))


def _format_duration(seconds: Any) -> str:
    total_seconds = int(_number(seconds))
    minutes, remaining_seconds = divmod(total_seconds, 60)
    return f"{minutes}m {remaining_seconds}s"


def _run_search_console_query(
    service: Any,
    site_url: str,
    start_date: date,
    end_date: date,
    dimensions: list[str],
    row_limit: int = 10,
) -> list[dict[str, Any]]:
    try:
        response = (
            service.searchanalytics()
            .query(
                siteUrl=site_url,
                body={
                    "startDate": start_date.isoformat(),
                    "endDate": end_date.isoformat(),
                    "dimensions": dimensions,
                    "rowLimit": row_limit,
                    "startRow": 0,
                },
            )
            .execute()
        )
    except HttpError as exc:
        message = _google_http_error_message(exc, "Unable to load Search Console data.")
        logger.exception("Google Search Console query failed: %s", message)
        raise ValueError(message) from exc

    rows = []
    for row in response.get("rows", []):
        keys = row.get("keys", [])
        item: dict[str, Any] = {
            "clicks": row.get("clicks", 0),
            "impressions": row.get("impressions", 0),
            "ctr": row.get("ctr", 0),
            "position": row.get("position", 0),
        }
        for index, dimension in enumerate(dimensions):
            item[dimension] = keys[index] if index < len(keys) else ""
        rows.append(item)
    return rows


def _search_console_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    clicks = sum(_number(row.get("clicks")) for row in rows)
    impressions = sum(_number(row.get("impressions")) for row in rows)
    weighted_position = sum(_number(row.get("position")) * _number(row.get("impressions")) for row in rows)
    return {
        "clicks": int(clicks),
        "impressions": int(impressions),
        "ctr": (clicks / impressions) if impressions else 0,
        "average_position": (weighted_position / impressions) if impressions else 0,
    }


def _ads_audit_summary(
    db: Session,
    tenant_id: UUID,
    location: Location,
    start_date: date,
    end_date: date,
) -> dict[str, Any] | None:
    filters = [
        AdsMetric.tenant_id == tenant_id,
        AdsMetric.location_id == location.id,
        AdsMetric.date >= start_date,
        AdsMetric.date <= end_date,
    ]
    rows = db.query(AdsMetric).filter(*filters).all()
    if not rows and not location.google_ads_customer_id:
        return None

    impressions = sum(int(row.impressions or 0) for row in rows)
    clicks = sum(int(row.clicks or 0) for row in rows)
    spend = sum((_decimal(row.spend) for row in rows), Decimal("0"))
    conversions = sum(int(row.conversions or 0) for row in rows)
    roas_weighted = sum((_decimal(row.roas) * _decimal(row.spend) for row in rows), Decimal("0"))
    campaigns = (
        db.query(
            AdsMetric.campaign_name.label("campaign_name"),
            func.coalesce(func.sum(AdsMetric.impressions), 0).label("impressions"),
            func.coalesce(func.sum(AdsMetric.clicks), 0).label("clicks"),
            func.coalesce(func.sum(AdsMetric.spend), 0).label("spend"),
            func.coalesce(func.sum(AdsMetric.conversions), 0).label("conversions"),
            func.coalesce(func.avg(AdsMetric.roas), 0).label("roas"),
        )
        .filter(*filters)
        .group_by(AdsMetric.campaign_name)
        .order_by(func.coalesce(func.sum(AdsMetric.spend), 0).desc())
        .limit(10)
        .all()
    )

    return {
        "customer_id": location.google_ads_customer_id,
        "summary": {
            "impressions": impressions,
            "clicks": clicks,
            "spend": float(spend),
            "conversions": conversions,
            "ctr": (clicks / impressions) if impressions else 0,
            "cpa": float(spend / conversions) if conversions else 0,
            "roas": float(roas_weighted / spend) if spend else 0,
        },
        "top_campaigns": [
            {
                "campaign_name": row.campaign_name or "Unassigned campaign",
                "impressions": int(row.impressions or 0),
                "clicks": int(row.clicks or 0),
                "spend": float(_decimal(row.spend)),
                "conversions": int(row.conversions or 0),
                "ctr": (_number(row.clicks) / _number(row.impressions)) if _number(row.impressions) else 0,
                "cpa": float(_decimal(row.spend) / _decimal(row.conversions)) if _decimal(row.conversions) else 0,
                "roas": float(_decimal(row.roas)),
            }
            for row in campaigns
        ],
    }


def fetch_search_console_audit(
    db: Session,
    tenant_id: UUID,
    location_id: UUID,
    days: int = 30,
) -> dict[str, Any]:
    location = (
        db.query(Location)
        .filter(
            Location.tenant_id == tenant_id,
            Location.id == location_id,
            Location.is_active.is_(True),
        )
        .first()
    )
    if location is None:
        raise ValueError("location not found")
    if not location.search_console_site_url:
        raise ValueError("Location is not connected to Search Console.")

    days = max(1, min(days, 365))
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    credentials = refresh_google_credentials(db, tenant_id)
    service = build("searchconsole", "v1", credentials=credentials, cache_discovery=False)
    daily = _run_search_console_query(service, location.search_console_site_url, start_date, end_date, ["date"], 90)
    return {
        "site_url": location.search_console_site_url,
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "days": days,
        },
        "summary": _search_console_summary(daily),
        "top_queries": _run_search_console_query(service, location.search_console_site_url, start_date, end_date, ["query"], 20),
        "top_pages": _run_search_console_query(service, location.search_console_site_url, start_date, end_date, ["page"], 20),
        "countries": _run_search_console_query(service, location.search_console_site_url, start_date, end_date, ["country"], 20),
        "devices": _run_search_console_query(service, location.search_console_site_url, start_date, end_date, ["device"], 10),
        "daily": daily,
    }


def fetch_search_console_dashboard(db: Session, tenant_id: UUID, days: int = 30) -> dict[str, Any]:
    location = _latest_ga4_location(db, tenant_id)
    if location is None or not location.search_console_site_url:
        location = (
            db.query(Location)
            .filter(
                Location.tenant_id == tenant_id,
                Location.is_active.is_(True),
                Location.search_console_site_url.isnot(None),
            )
            .order_by(Location.updated_at.desc())
            .first()
        )
    if location is None or not location.search_console_site_url:
        return {
            "status": "not_connected",
            "summary": {"clicks": 0, "impressions": 0, "ctr": 0, "average_position": 0},
            "top_queries": [],
            "top_pages": [],
        }

    audit = fetch_search_console_audit(db, tenant_id, location.id, days=days)
    return {
        "status": "connected",
        "website": {
            "location_id": str(location.id),
            "name": location.name,
            "domain_url": location.website,
            "search_console_site_url": location.search_console_site_url,
        },
        "summary": audit["summary"],
        "top_queries": audit["top_queries"][:10],
        "top_pages": audit["top_pages"][:10],
    }


def fetch_ga4_site_audit(
    db: Session,
    tenant_id: UUID,
    location_id: Optional[UUID] = None,
    days: int = 30,
) -> dict[str, Any]:
    location = _get_audited_location(db, tenant_id, location_id)
    days = max(1, min(days, 365))
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    credentials = refresh_google_credentials(db, tenant_id)
    service = build("analyticsdata", "v1beta", credentials=credentials, cache_discovery=False)

    summary_rows, summary_metrics = _first_report(
        service,
        location.ga4_property_id,
        start_date,
        end_date,
        [],
        [
            ["sessions", "activeUsers", "totalUsers", "screenPageViews", "engagementRate", "averageSessionDuration", "eventCount", "keyEvents", "totalRevenue"],
            ["sessions", "activeUsers", "totalUsers", "screenPageViews", "engagementRate", "averageSessionDuration", "eventCount", "conversions", "totalRevenue"],
            ["sessions", "activeUsers", "totalUsers", "screenPageViews", "engagementRate", "averageSessionDuration", "eventCount", "totalRevenue"],
        ],
        limit=1,
        order_metric="sessions",
    )
    summary = summary_rows[0] if summary_rows else {}
    conversions_metric = "keyEvents" if "keyEvents" in summary_metrics else "conversions" if "conversions" in summary_metrics else None
    sessions = _number(summary.get("sessions"))
    conversions = _number(summary.get(conversions_metric)) if conversions_metric else 0
    revenue = _number(summary.get("totalRevenue"))

    channel_rows = _run_ga4_report(
        service,
        location.ga4_property_id,
        start_date,
        end_date,
        ["sessionDefaultChannelGroup"],
        ["sessions", "activeUsers", "engagementRate", "averageSessionDuration", "totalRevenue"],
        limit=20,
        order_metric="sessions",
    )
    country_rows = _run_ga4_report(
        service,
        location.ga4_property_id,
        start_date,
        end_date,
        ["country"],
        ["sessions", "activeUsers", "engagementRate"],
        limit=20,
        order_metric="sessions",
    )
    top_url_rows = _run_ga4_report(
        service,
        location.ga4_property_id,
        start_date,
        end_date,
        ["pagePathPlusQueryString", "pageTitle"],
        ["sessions", "screenPageViews", "activeUsers", "engagementRate", "averageSessionDuration"],
        limit=20,
        order_metric="sessions",
    )
    event_rows = _run_ga4_report(
        service,
        location.ga4_property_id,
        start_date,
        end_date,
        ["eventName"],
        ["eventCount", "activeUsers"],
        limit=5,
        dimension_filter={
            "filter": {
                "fieldName": "eventName",
                "stringFilter": {
                    "matchType": "CONTAINS",
                    "value": "click",
                    "caseSensitive": False,
                },
            }
        },
        order_metric="eventCount",
    )
    if not event_rows:
        event_rows = _run_ga4_report(
            service,
            location.ga4_property_id,
            start_date,
            end_date,
            ["eventName"],
            ["eventCount", "activeUsers"],
            limit=5,
            order_metric="eventCount",
        )

    return {
        "website": {
            "location_id": str(location.id),
            "name": location.name,
            "domain_url": location.website,
            "ga4_property_id": location.ga4_property_id,
            "search_console_site_url": location.search_console_site_url,
            "google_ads_customer_id": location.google_ads_customer_id,
            "is_full_audit_ready": bool(location.ga4_property_id and location.search_console_site_url),
        },
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "days": days,
        },
        "kpis": {
            "sessions": int(sessions),
            "active_users": int(_number(summary.get("activeUsers"))),
            "total_users": int(_number(summary.get("totalUsers"))),
            "pageviews": int(_number(summary.get("screenPageViews"))),
            "engagement_rate": _number(summary.get("engagementRate")),
            "average_engagement_duration": _format_duration(summary.get("averageSessionDuration")),
            "event_count": int(_number(summary.get("eventCount"))),
            "conversions": int(conversions),
            "total_revenue": revenue,
            "conversion_rate": (conversions / sessions) if sessions else 0,
        },
        "traffic_by_channel": channel_rows,
        "sessions_by_channel": [
            {
                "channel": row.get("sessionDefaultChannelGroup", "Unassigned"),
                "sessions": int(_number(row.get("sessions"))),
            }
            for row in channel_rows
        ],
        "countries": country_rows,
        "top_click_events": event_rows,
        "top_urls": top_url_rows,
        "search_console": fetch_search_console_audit(db, tenant_id, location.id, days=days)
        if location.search_console_site_url
        else None,
        "google_ads": _ads_audit_summary(db, tenant_id, location, start_date, end_date),
    }


def _run_report(service: Any, property_id: str, start_date: date, end_date: date, conversion_metric: str | None):
    metric_names = ["sessions", "activeUsers", "screenPageViews", "totalRevenue"]
    if conversion_metric is not None:
        metric_names.insert(3, conversion_metric)

    return (
        service.properties()
        .runReport(
            property=property_id,
            body={
                "dateRanges": [{"startDate": start_date.isoformat(), "endDate": end_date.isoformat()}],
                "dimensions": [{"name": "date"}],
                "metrics": [{"name": metric_name} for metric_name in metric_names],
                "orderBys": [{"dimension": {"dimensionName": "date"}}],
            },
        )
        .execute()
    )


def fetch_ga4_daily_metrics(property_id: str, start_date: date, end_date: date, credentials: Credentials) -> list[dict[str, Any]]:
    service = build("analyticsdata", "v1beta", credentials=credentials, cache_discovery=False)
    response = None
    conversion_metric = None
    for candidate in ("keyEvents", "conversions", None):
        try:
            response = _run_report(service, property_id, start_date, end_date, candidate)
            conversion_metric = candidate
            break
        except HttpError:
            if candidate is None:
                raise

    metric_headers = [header["name"] for header in response.get("metricHeaders", [])]
    rows: list[dict[str, Any]] = []
    for row in response.get("rows", []):
        metric_values = {
            metric_headers[index]: value.get("value", "0")
            for index, value in enumerate(row.get("metricValues", []))
        }
        day = datetime.strptime(row["dimensionValues"][0]["value"], "%Y%m%d").date()
        rows.append(
            {
                "date": day,
                "sessions": int(float(metric_values.get("sessions", 0))),
                "users": int(float(metric_values.get("activeUsers", 0))),
                "pageviews": int(float(metric_values.get("screenPageViews", 0))),
                "conversions": int(float(metric_values.get(conversion_metric or "", 0))),
                "revenue": Decimal(str(metric_values.get("totalRevenue", 0))),
            }
        )
    return rows


def sync_ga4_metrics(db: Session, tenant_id: UUID, location_id: UUID, days: int = 30) -> int:
    location = (
        db.query(Location)
        .filter(Location.tenant_id == tenant_id, Location.id == location_id, Location.is_active.is_(True))
        .first()
    )
    if location is None:
        raise ValueError("location not found")
    if not location.ga4_property_id:
        raise ValueError("Location is not connected to a GA4 property")

    days = max(1, min(days, 365))
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    credentials = refresh_google_credentials(db, tenant_id)
    metrics_by_date = {
        metric["date"]: metric
        for metric in fetch_ga4_daily_metrics(location.ga4_property_id, start_date, end_date, credentials)
    }

    imported = 0
    for offset in range(days):
        metric_date = start_date + timedelta(days=offset)
        metric = metrics_by_date.get(
            metric_date,
            {
                "date": metric_date,
                "sessions": 0,
                "users": 0,
                "pageviews": 0,
                "conversions": 0,
                "revenue": Decimal("0"),
            },
        )
        sessions = metric["sessions"]
        conversions = metric["conversions"]
        conversion_rate = Decimal(conversions) / Decimal(sessions) if sessions else Decimal("0")
        daily_metric = (
            db.query(DailyMetric)
            .filter(
                DailyMetric.tenant_id == tenant_id,
                DailyMetric.location_id == location_id,
                DailyMetric.date == metric_date,
                DailyMetric.source == "ga4",
            )
            .first()
        )
        if daily_metric is None:
            daily_metric = DailyMetric(
                tenant_id=tenant_id,
                location_id=location_id,
                date=metric_date,
                source="ga4",
            )
            db.add(daily_metric)

        daily_metric.sessions = sessions
        daily_metric.users = metric["users"]
        daily_metric.pageviews = metric["pageviews"]
        daily_metric.conversions = conversions
        daily_metric.revenue = metric["revenue"]
        daily_metric.conversion_rate = conversion_rate
        imported += 1

    db.commit()
    return imported
