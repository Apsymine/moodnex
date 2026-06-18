from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.models import User
from app.schemas.location import (
    LocationCreate,
    LocationGa4ConnectRequest,
    LocationGa4SyncRequest,
    LocationGa4SyncResponse,
    LocationGoogleAdsConnectRequest,
    LocationGoogleAdsSyncRequest,
    LocationGoogleAdsSyncResponse,
    LocationMetaConnectRequest,
    LocationMetaSocialSyncRequest,
    LocationMetaSocialSyncResponse,
    LocationRead,
    LocationSearchConsoleConnectRequest,
    LocationUpdate,
)
from app.services.location_service import (
    create_location,
    delete_location,
    get_location,
    list_locations,
    update_location,
)
from app.services.google_ga4_service import sync_ga4_metrics
from app.services.google_ads_service import sync_google_ads_metrics
from app.services.meta_service import sync_meta_social_metrics


router = APIRouter()


@router.get("", response_model=list[LocationRead])
def read_locations(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[LocationRead]:
    return list_locations(db, current_user.tenant_id, skip=skip, limit=limit)


@router.post("", response_model=LocationRead, status_code=status.HTTP_201_CREATED)
def create_current_tenant_location(
    payload: LocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    return create_location(db, current_user.tenant_id, payload)


@router.get("/{location_id}", response_model=LocationRead)
def read_location(
    location_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    location = get_location(db, current_user.tenant_id, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )
    return location


@router.patch("/{location_id}", response_model=LocationRead)
def update_current_tenant_location(
    location_id: UUID,
    payload: LocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    location = update_location(db, current_user.tenant_id, location_id, payload)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )
    return location


@router.delete("/{location_id}")
def delete_current_tenant_location(
    location_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict[str, str]:
    location = delete_location(db, current_user.tenant_id, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )
    return {"status": "deleted"}


@router.post("/{location_id}/connect-ga4", response_model=LocationRead)
def connect_location_ga4(
    location_id: UUID,
    payload: LocationGa4ConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    location = get_location(db, current_user.tenant_id, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )

    location.ga4_property_id = payload.ga4_property_id
    db.commit()
    db.refresh(location)
    return location


@router.post("/{location_id}/connect-search-console", response_model=LocationRead)
def connect_location_search_console(
    location_id: UUID,
    payload: LocationSearchConsoleConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    location = get_location(db, current_user.tenant_id, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )

    location.search_console_site_url = payload.site_url
    db.commit()
    db.refresh(location)
    return location


@router.post("/{location_id}/connect-google-ads", response_model=LocationRead)
def connect_location_google_ads(
    location_id: UUID,
    payload: LocationGoogleAdsConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    location = get_location(db, current_user.tenant_id, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )

    location.google_ads_customer_id = payload.customer_id.strip()
    db.commit()
    db.refresh(location)
    return location


@router.post("/{location_id}/connect-meta", response_model=LocationRead)
def connect_location_meta(
    location_id: UUID,
    payload: LocationMetaConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationRead:
    location = get_location(db, current_user.tenant_id, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )

    location.meta_account_id = payload.account_id.strip()
    db.commit()
    db.refresh(location)
    return location


@router.post("/{location_id}/sync-ga4", response_model=LocationGa4SyncResponse)
def sync_location_ga4(
    location_id: UUID,
    payload: Optional[LocationGa4SyncRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationGa4SyncResponse:
    try:
        days_imported = sync_ga4_metrics(
            db,
            current_user.tenant_id,
            location_id,
            days=payload.days if payload is not None else 30,
        )
    except ValueError as exc:
        message = str(exc)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if message == "location not found" else status.HTTP_400_BAD_REQUEST,
            detail=message,
        )
    return LocationGa4SyncResponse(status="synced", days_imported=days_imported)


@router.post("/{location_id}/sync-google-ads", response_model=LocationGoogleAdsSyncResponse)
def sync_location_google_ads(
    location_id: UUID,
    payload: Optional[LocationGoogleAdsSyncRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationGoogleAdsSyncResponse:
    try:
        rows_imported = sync_google_ads_metrics(
            db,
            current_user.tenant_id,
            location_id,
            days=payload.days if payload is not None else 30,
        )
    except ValueError as exc:
        message = str(exc)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if message == "location not found" else status.HTTP_400_BAD_REQUEST,
            detail=message,
        )
    return LocationGoogleAdsSyncResponse(status="synced", rows_imported=rows_imported)


@router.post("/{location_id}/sync-meta-social", response_model=LocationMetaSocialSyncResponse)
def sync_location_meta_social(
    location_id: UUID,
    payload: Optional[LocationMetaSocialSyncRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LocationMetaSocialSyncResponse:
    try:
        rows_imported = sync_meta_social_metrics(
            db,
            current_user.tenant_id,
            location_id,
            days=payload.days if payload is not None else 30,
        )
    except ValueError as exc:
        message = str(exc)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if message == "location not found" else status.HTTP_400_BAD_REQUEST,
            detail=message,
        )
    return LocationMetaSocialSyncResponse(status="synced", rows_imported=rows_imported)
