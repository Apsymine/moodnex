from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.core.config import settings
from app.models import User
from app.services.google_ga4_service import (
    GA4_SCOPES,
    OAUTH_PKCE_ENABLED,
    GoogleOAuthTokenExchangeError,
    build_google_oauth_url,
    exchange_code_for_tokens,
    list_ga4_properties,
    list_search_console_sites,
    parse_google_oauth_state,
    store_google_tokens,
)
from app.services.meta_service import (
    META_SCOPES,
    build_meta_oauth_url,
    exchange_meta_code_for_tokens,
    list_meta_accounts,
    parse_meta_oauth_state,
    store_meta_tokens,
)


router = APIRouter()
logger = logging.getLogger(__name__)


def _redirect_to_connect(params: dict[str, str]) -> RedirectResponse:
    return RedirectResponse(url=f"{settings.FRONTEND_URL.rstrip('/')}/connect?{urlencode(params)}")


@router.get("/google/auth-url")
def get_google_auth_url(
    current_user: User = Depends(get_current_active_user),
) -> dict[str, str]:
    try:
        logger.info(
            "Google auth-url requested: tenant_id=%s user_id=%s redirect_uri=%s client_id_prefix=%s",
            current_user.tenant_id,
            current_user.id,
            settings.GOOGLE_REDIRECT_URI,
            (settings.GOOGLE_CLIENT_ID or "")[:12],
        )
        auth_url = build_google_oauth_url(current_user.tenant_id, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"auth_url": auth_url}


@router.get("/google/debug-config")
def get_google_debug_config(
    current_user: User = Depends(get_current_active_user),
) -> dict[str, object]:
    logger.info(
        "Google debug-config requested: tenant_id=%s user_id=%s redirect_uri=%s client_id_configured=%s client_secret_configured=%s",
        current_user.tenant_id,
        current_user.id,
        settings.GOOGLE_REDIRECT_URI,
        bool(settings.GOOGLE_CLIENT_ID),
        bool(settings.GOOGLE_CLIENT_SECRET),
    )
    return {
        "google_client_id_configured": bool(settings.GOOGLE_CLIENT_ID),
        "google_client_secret_configured": bool(settings.GOOGLE_CLIENT_SECRET),
        "google_redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "scopes": GA4_SCOPES,
        "pkce_enabled": OAUTH_PKCE_ENABLED,
    }


@router.get("/meta/auth-url")
def get_meta_auth_url(
    current_user: User = Depends(get_current_active_user),
) -> dict[str, str]:
    try:
        auth_url = build_meta_oauth_url(current_user.tenant_id, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"auth_url": auth_url}


@router.get("/meta/debug-config")
def get_meta_debug_config(
    current_user: User = Depends(get_current_active_user),
) -> dict[str, object]:
    return {
        "meta_app_id_configured": bool(settings.META_APP_ID),
        "meta_app_secret_configured": bool(settings.META_APP_SECRET),
        "meta_redirect_uri": settings.META_REDIRECT_URI,
        "graph_api_version": settings.META_GRAPH_API_VERSION,
        "scopes": META_SCOPES,
    }


@router.get("/google/callback")
def google_callback(
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    logger.info(
        "Google OAuth callback received: code_exists=%s state_exists=%s error=%s redirect_uri=%s client_id_prefix=%s",
        bool(code),
        bool(state),
        error,
        settings.GOOGLE_REDIRECT_URI,
        (settings.GOOGLE_CLIENT_ID or "")[:12],
    )
    if error:
        return _redirect_to_connect({"google": "error", "message": error})
    if not code or not state:
        return _redirect_to_connect({"google": "error", "message": "missing_oauth_code"})

    try:
        state_payload = parse_google_oauth_state(state)
        tenant_id = UUID(state_payload["tenant_id"])
        tokens = exchange_code_for_tokens(code, state)
        store_google_tokens(db, tenant_id, tokens)
    except GoogleOAuthTokenExchangeError as exc:
        return _redirect_to_connect(
            {
                "google": "error",
                "message": exc.error_type,
                "description": exc.description,
            }
        )
    except Exception as exc:
        logger.exception("Google OAuth callback failed: error_type=%s description=%s", type(exc).__name__, str(exc))
        return _redirect_to_connect(
            {
                "google": "error",
                "message": type(exc).__name__,
                "description": str(exc),
            }
        )

    return _redirect_to_connect({"google": "connected"})


@router.get("/meta/callback")
def meta_callback(
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    error_description: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    if error:
        return _redirect_to_connect({"meta": "error", "message": error, "description": error_description or ""})
    if not code or not state:
        return _redirect_to_connect({"meta": "error", "message": "missing_oauth_code"})

    try:
        state_payload = parse_meta_oauth_state(state)
        tenant_id = UUID(state_payload["tenant_id"])
        tokens = exchange_meta_code_for_tokens(code)
        store_meta_tokens(db, tenant_id, tokens)
    except Exception as exc:
        logger.exception("Meta OAuth callback failed: error_type=%s description=%s", type(exc).__name__, str(exc))
        return _redirect_to_connect(
            {
                "meta": "error",
                "message": type(exc).__name__,
                "description": str(exc),
            }
        )

    return _redirect_to_connect({"meta": "connected"})


@router.get("/google/ga4-properties")
def get_ga4_properties(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[dict[str, str]]:
    try:
        return list_ga4_properties(db, current_user.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/google/search-console-sites")
def get_search_console_sites(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[dict[str, str]]:
    try:
        return list_search_console_sites(db, current_user.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/meta/accounts")
def get_meta_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[dict[str, object]]:
    try:
        return list_meta_accounts(db, current_user.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
