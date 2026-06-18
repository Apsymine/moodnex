from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.models import Location, User
from app.schemas.insight import InsightGenerateRequest, InsightGenerateResponse, InsightRead, InsightStatus, InsightStatusUpdate
from app.services.insight_engine import generate_insights, list_insights, update_insight_status
from app.services.strategic_analysis_service import generate_strategic_analysis


router = APIRouter()


def _ensure_location_belongs_to_tenant(db: Session, tenant_id: UUID, location_id: UUID) -> None:
    location = (
        db.query(Location.id)
        .filter(
            Location.tenant_id == tenant_id,
            Location.id == location_id,
            Location.is_active.is_(True),
        )
        .first()
    )
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="location not found",
        )


@router.get("", response_model=list[InsightRead])
def read_insights(
    location_id: Optional[UUID] = None,
    status: Optional[InsightStatus] = None,
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[InsightRead]:
    return list_insights(db, current_user.tenant_id, location_id, status, limit)


@router.get("/strategic-analysis")
def read_strategic_analysis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return generate_strategic_analysis(db, current_user.tenant_id)


@router.post("/generate", response_model=InsightGenerateResponse)
def generate_tenant_insights(
    payload: InsightGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> InsightGenerateResponse:
    if payload.location_id is not None:
        _ensure_location_belongs_to_tenant(db, current_user.tenant_id, payload.location_id)

    insights = generate_insights(
        db=db,
        tenant_id=current_user.tenant_id,
        location_id=payload.location_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        use_ai=payload.use_ai,
    )
    return InsightGenerateResponse(generated_count=len(insights), insights=insights)


@router.patch("/{insight_id}/status", response_model=InsightRead)
def update_status(
    insight_id: UUID,
    payload: InsightStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> InsightRead:
    insight = update_insight_status(db, current_user.tenant_id, insight_id, payload.status)
    if insight is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="insight not found",
        )
    return insight
