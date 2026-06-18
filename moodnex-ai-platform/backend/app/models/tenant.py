import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    industry = Column(String, nullable=True)
    plan = Column(String, nullable=False, default="starter", server_default="starter")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now())

    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    locations = relationship("Location", back_populates="tenant", cascade="all, delete-orphan")
    api_connections = relationship("ApiConnection", back_populates="tenant", cascade="all, delete-orphan")
    daily_metrics = relationship("DailyMetric", back_populates="tenant", cascade="all, delete-orphan")
    ads_metrics = relationship("AdsMetric", back_populates="tenant", cascade="all, delete-orphan")
    local_metrics = relationship("LocalMetric", back_populates="tenant", cascade="all, delete-orphan")
    insights = relationship("Insight", back_populates="tenant", cascade="all, delete-orphan")
