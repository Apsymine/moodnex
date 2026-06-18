from __future__ import annotations

import base64
import json
import logging
import urllib.parse
import urllib.request
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AdsMetric, ApiConnection, Location


logger = logging.getLogger(__name__)

META_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "read_insights",
    "ads_read",
    "instagram_basic",
    "instagram_manage_insights",
    "threads_basic",
    "threads_manage_insights",
]


def _graph_base_url() -> str:
    return f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"


def _require_meta_settings() -> None:
    if not settings.META_APP_ID or not settings.META_APP_SECRET:
        raise ValueError("Meta OAuth credentials are not configured")


def _encode_state(tenant_id: UUID, user_id: UUID) -> str:
    payload = {
        "tenant_id": str(tenant_id),
        "user_id": str(user_id),
        "purpose": "meta_oauth",
    }
    return base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8")


def parse_meta_oauth_state(state: str) -> dict[str, str]:
    try:
        payload = json.loads(base64.urlsafe_b64decode(state.encode("utf-8")).decode("utf-8"))
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid Meta OAuth state") from exc

    if payload.get("purpose") != "meta_oauth":
        raise ValueError("Invalid Meta OAuth purpose")
    return payload


def build_meta_oauth_url(tenant_id: UUID, user_id: UUID) -> str:
    _require_meta_settings()
    query = urllib.parse.urlencode(
        {
            "client_id": settings.META_APP_ID,
            "redirect_uri": settings.META_REDIRECT_URI,
            "state": _encode_state(tenant_id, user_id),
            "scope": ",".join(META_SCOPES),
            "response_type": "code",
        }
    )
    return f"https://www.facebook.com/{settings.META_GRAPH_API_VERSION}/dialog/oauth?{query}"


def _request_json(url: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    target_url = url
    if params:
        target_url = f"{url}?{urllib.parse.urlencode(params)}"

    try:
        with urllib.request.urlopen(target_url, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            payload = json.loads(body)
            message = payload.get("error", {}).get("message") or body
        except json.JSONDecodeError:
            message = body
        raise ValueError(f"Meta Graph API request failed: {message}") from exc


def exchange_meta_code_for_tokens(code: str) -> dict[str, Any]:
    _require_meta_settings()
    return _request_json(
        f"{_graph_base_url()}/oauth/access_token",
        {
            "client_id": settings.META_APP_ID,
            "client_secret": settings.META_APP_SECRET,
            "redirect_uri": settings.META_REDIRECT_URI,
            "code": code,
        },
    )


def _encrypt_token_placeholder(token: Optional[str]) -> Optional[str]:
    return token


def _decrypt_token_placeholder(token: Optional[str]) -> Optional[str]:
    return token


def _get_meta_connection(db: Session, tenant_id: UUID) -> Optional[ApiConnection]:
    return (
        db.query(ApiConnection)
        .filter(ApiConnection.tenant_id == tenant_id, ApiConnection.provider == "meta")
        .order_by(ApiConnection.updated_at.desc())
        .first()
    )


def store_meta_tokens(db: Session, tenant_id: UUID, tokens: dict[str, Any]) -> ApiConnection:
    connection = _get_meta_connection(db, tenant_id)
    if connection is None:
        connection = ApiConnection(tenant_id=tenant_id, provider="meta")
        db.add(connection)

    connection.access_token_encrypted = _encrypt_token_placeholder(tokens.get("access_token"))
    connection.status = "connected"
    db.commit()
    db.refresh(connection)
    return connection


def _meta_access_token(db: Session, tenant_id: UUID) -> str:
    connection = _get_meta_connection(db, tenant_id)
    if connection is None or connection.status != "connected":
        raise ValueError("Meta is not connected")
    token = _decrypt_token_placeholder(connection.access_token_encrypted)
    if not token:
        raise ValueError("Meta access token is missing. Reconnect Meta.")
    return token


def list_meta_accounts(db: Session, tenant_id: UUID) -> list[dict[str, Any]]:
    token = _meta_access_token(db, tenant_id)
    payload = _request_json(
        f"{_graph_base_url()}/me/accounts",
        {
            "access_token": token,
            "fields": "id,name,instagram_business_account{id,name,username}",
            "limit": 100,
        },
    )
    accounts: list[dict[str, Any]] = []
    for account in payload.get("data", []):
        instagram_account = account.get("instagram_business_account")
        accounts.append(
            {
                "account_id": account.get("id"),
                "name": account.get("name") or "Meta account",
                "type": "facebook_page",
                "instagram_business_account": instagram_account,
            }
        )
        if instagram_account and instagram_account.get("id"):
            username = instagram_account.get("username")
            accounts.append(
                {
                    "account_id": instagram_account.get("id"),
                    "name": f"Instagram: @{username}" if username else instagram_account.get("name") or "Instagram account",
                    "type": "instagram_business",
                    "instagram_business_account": instagram_account,
                }
            )
    return accounts


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value or 0))


def _daily_values(payload: dict[str, Any]) -> dict[date, dict[str, Decimal]]:
    by_day: dict[date, dict[str, Decimal]] = {}
    for metric in payload.get("data", []):
        metric_name = metric.get("name") or "metric"
        for value in metric.get("values", []):
            end_time = str(value.get("end_time", ""))[:10]
            if not end_time:
                continue
            metric_date = date.fromisoformat(end_time)
            by_day.setdefault(metric_date, {})[metric_name] = _decimal(value.get("value"))
    return by_day


def _build_social_rows(payload: dict[str, Any], campaign_name: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for metric_date, metrics in _daily_values(payload).items():
        impressions = metrics.get("page_impressions") or metrics.get("impressions") or metrics.get("reach") or metrics.get("views") or 0
        engagements = (
            metrics.get("page_post_engagements")
            or metrics.get("profile_views")
            or sum(metrics.get(name, 0) for name in ["likes", "replies", "reposts", "quotes"])
            or 0
        )
        rows.append(
            {
                "date": metric_date,
                "campaign_name": campaign_name,
                "impressions": int(impressions),
                "clicks": int(engagements),
                "spend": Decimal("0"),
                "conversions": 0,
                "cpa": Decimal("0"),
                "roas": Decimal("0"),
            }
        )
    return rows


def _fetch_social_rows(
    token: str,
    account_id: str,
    endpoint: str,
    metric: str,
    campaign_name: str,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    payload = _request_json(
        f"{_graph_base_url()}/{account_id}/{endpoint}",
        {
            "access_token": token,
            "metric": metric,
            "period": "day",
            "since": start_date.isoformat(),
            "until": end_date.isoformat(),
        },
    )
    return _build_social_rows(payload, campaign_name)


def fetch_meta_social_metrics(
    db: Session,
    tenant_id: UUID,
    account_id: str,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    token = _meta_access_token(db, tenant_id)
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    fetchers = [
        ("insights", "page_impressions,page_post_engagements", "Facebook Page social analytics"),
        ("insights", "impressions,reach,profile_views", "Instagram social analytics"),
        ("threads_insights", "views,likes,replies,reposts,quotes", "Threads social analytics"),
    ]

    for endpoint, metric, campaign_name in fetchers:
        try:
            rows.extend(_fetch_social_rows(token, account_id, endpoint, metric, campaign_name, start_date, end_date))
        except ValueError as exc:
            errors.append(str(exc))

    if not rows and errors:
        raise ValueError(errors[0])
    return rows


def sync_meta_social_metrics(db: Session, tenant_id: UUID, location_id: UUID, days: int = 30) -> int:
    location = (
        db.query(Location)
        .filter(Location.tenant_id == tenant_id, Location.id == location_id, Location.is_active.is_(True))
        .first()
    )
    if location is None:
        raise ValueError("location not found")
    if not location.meta_account_id:
        raise ValueError("Location is not connected to a Meta account.")

    days = max(1, min(days, 365))
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    rows = fetch_meta_social_metrics(db, tenant_id, location.meta_account_id, start_date, end_date)

    db.query(AdsMetric).filter(
        AdsMetric.tenant_id == tenant_id,
        AdsMetric.location_id == location_id,
        AdsMetric.platform == "meta_social",
        AdsMetric.date >= start_date,
        AdsMetric.date <= end_date,
    ).delete(synchronize_session=False)

    for row in rows:
        db.add(
            AdsMetric(
                tenant_id=tenant_id,
                location_id=location_id,
                date=row["date"],
                platform="meta_social",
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
