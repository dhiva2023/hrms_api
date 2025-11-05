from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class LocalSettingsBase(BaseModel):
    selectedCountry: str = Field(..., title="Selected Country")
    selectedTimezone: str = Field(..., title="Selected Timezone")
    selectedCurrency: str = Field(..., title="Selected Currency")
    selectedDateFormat: str = Field(..., title="Selected Date Format")
    selectedLanguage: str = Field(..., title="Selected Language")
    selectedTimeFormat: str = Field(..., title="Selected Time Format")
    autoDetect: bool = Field(False, title="Auto Detect Settings")
    regionType: str = Field(..., title="Region Type")


class LocalSettingsCreate(LocalSettingsBase):
    domain_id: str
    email: EmailStr


class LocalSettingsResponse(LocalSettingsBase):
    id: str
    domain_id: str
    email: EmailStr
    created_at: datetime
    updated_at: datetime
