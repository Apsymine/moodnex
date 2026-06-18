import uuid
from datetime import datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class DailyMetric(Base):
    __tablename__ = "daily_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    location_id = Column(UUID(as_uuid=True), ForeignKey("locations.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    source = Column(String, nullable=False, default="ga4", server_default="ga4")
    sessions = Column(Integer, nullable=False, default=0, server_default="0")
    users = Column(Integer, nullable=False, default=0, server_default="0")
    pageviews = Column(Integer, nullable=False, default=0, server_default="0")
    conversions = Column(Integer, nullable=False, default=0, server_default="0")
    revenue = Column(Numeric, nullable=False, default=0, server_default="0")
    conversion_rate = Column(Numeric, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    tenant = relationship("Tenant", back_populates="daily_metrics")
    location = relationship("Location", back_populates="daily_metrics")
