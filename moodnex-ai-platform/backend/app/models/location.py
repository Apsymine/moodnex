import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class Location(Base):
    __tablename__ = "locations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    brand = Column(String, nullable=True)
    city = Column(String, nullable=True)
    country = Column(String, nullable=True)
    website = Column(String, nullable=True)
    ga4_property_id = Column(String, nullable=True)
    search_console_site_url = Column(String, nullable=True)
    google_ads_customer_id = Column(String, nullable=True)
    meta_account_id = Column(String, nullable=True)
    google_business_profile_id = Column(String, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now())

    tenant = relationship("Tenant", back_populates="locations")
    daily_metrics = relationship("DailyMetric", back_populates="location", cascade="all, delete-orphan")
    ads_metrics = relationship("AdsMetric", back_populates="location", cascade="all, delete-orphan")
    local_metrics = relationship("LocalMetric", back_populates="location", cascade="all, delete-orphan")
    insights = relationship("Insight", back_populates="location", cascade="all, delete-orphan")
