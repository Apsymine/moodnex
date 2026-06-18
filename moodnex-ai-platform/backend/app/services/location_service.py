from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Location
from app.schemas.location import LocationCreate, LocationUpdate


def list_locations(
    db: Session,
    tenant_id: UUID,
    skip: int = 0,
    limit: int = 100,
) -> list[Location]:
    return (
        db.query(Location)
        .filter(Location.tenant_id == tenant_id, Location.is_active.is_(True))
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_location(db: Session, tenant_id: UUID, location_id: UUID) -> Optional[Location]:
    return (
        db.query(Location)
        .filter(Location.tenant_id == tenant_id, Location.id == location_id)
        .first()
    )


def create_location(db: Session, tenant_id: UUID, payload: LocationCreate) -> Location:
    location = Location(
        tenant_id=tenant_id,
        **payload.model_dump(),
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


def update_location(
    db: Session,
    tenant_id: UUID,
    location_id: UUID,
    payload: LocationUpdate,
) -> Optional[Location]:
    location = get_location(db, tenant_id, location_id)
    if location is None:
        return None

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(location, field, value)

    db.commit()
    db.refresh(location)
    return location


def delete_location(db: Session, tenant_id: UUID, location_id: UUID) -> Optional[Location]:
    location = get_location(db, tenant_id, location_id)
    if location is None:
        return None

    location.is_active = False
    db.commit()
    db.refresh(location)
    return location
