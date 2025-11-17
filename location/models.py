from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime

class LocationBase(BaseModel):
    name: str = Field(..., title="Location Name", min_length=2)
    city: str = Field(..., title="City")
    country: str = Field(..., title="Country")
    contactName: str = Field(..., title="Contact Person")
    mobileNumber: str = Field(..., title="Mobile Number", min_length=5)
    postalCode: str = Field(..., title="Postal Code")
    timeZone: str = Field(..., title="Time Zone")
    address: str = Field(..., title="Full Address")
    image: Optional[str] = Field(None, title="Image URL or Base64")
    isPrimary: Optional[bool] = Field(False, title="Is Primary Location")
    syncEnabled: Optional[bool] = Field(False, title="Sync Enabled")
    locationType: Optional[str] = Field("office", title="Location Type")
    is_active: Optional[bool] = True  

class Location(LocationBase):
    domain_id: str
    email: EmailStr

class LocationResponse(LocationBase):
    id: str
    domain_id: str
    email: EmailStr
    created_at: datetime
    updated_at: datetime

class ActivateResponse(BaseModel):
    success: bool
    message: str