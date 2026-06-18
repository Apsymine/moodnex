import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class Insight(Base):
    __tablename__ = "insights"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    location_id = Column(UUID(as_uuid=True), ForeignKey("locations.id"), nullable=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=True)
    priority = Column(String, nullable=False, default="medium", server_default="medium")
    category = Column(String, nullable=True)
    status = Column(String, nullable=False, default="open", server_default="open")
    generated_by = Column(String, nullable=False, default="ai", server_default="ai")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    tenant = relationship("Tenant", back_populates="insights")
    location = relationship("Location", back_populates="insights")
