from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import AnyUrl, BaseModel, ConfigDict, Field, TypeAdapter, field_validator


url_adapter = TypeAdapter(AnyUrl)


class LocationBase(BaseModel):
    name: str = Field(..., min_length=1)
    brand: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    website: Optional[str] = None
    ga4_property_id: Optional[str] = None
    search_console_site_url: Optional[str] = None
    google_ads_customer_id: Optional[str] = None
    meta_account_id: Optional[str] = None
    google_business_profile_id: Optional[str] = None

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        url_adapter.validate_python(value)
        return value


class LocationCreate(LocationBase):
    pass


class LocationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1)
    brand: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    website: Optional[str] = None
    ga4_property_id: Optional[str] = None
    search_console_site_url: Optional[str] = None
    google_ads_customer_id: Optional[str] = None
    meta_account_id: Optional[str] = None
    google_business_profile_id: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        url_adapter.validate_python(value)
        return value


class LocationRead(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    brand: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    website: Optional[str] = None
    ga4_property_id: Optional[str] = None
    search_console_site_url: Optional[str] = None
    google_ads_customer_id: Optional[str] = None
    meta_account_id: Optional[str] = None
    google_business_profile_id: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LocationGa4ConnectRequest(BaseModel):
    ga4_property_id: str = Field(..., min_length=1)


class LocationSearchConsoleConnectRequest(BaseModel):
    site_url: str = Field(..., min_length=1)


class LocationGoogleAdsConnectRequest(BaseModel):
    customer_id: str = Field(..., min_length=1)


class LocationMetaConnectRequest(BaseModel):
    account_id: str = Field(..., min_length=1)


class LocationGa4SyncRequest(BaseModel):
    days: int = Field(default=30, ge=1, le=365)


class LocationGa4SyncResponse(BaseModel):
    status: str
    days_imported: int


class LocationGoogleAdsSyncRequest(BaseModel):
    days: int = Field(default=30, ge=1, le=365)


class LocationGoogleAdsSyncResponse(BaseModel):
    status: str
    rows_imported: int


class LocationMetaSocialSyncRequest(BaseModel):
    days: int = Field(default=30, ge=1, le=365)


class LocationMetaSocialSyncResponse(BaseModel):
    status: str
    rows_imported: int
