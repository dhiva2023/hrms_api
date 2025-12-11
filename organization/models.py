from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class OrganizationBase(BaseModel):

    organization_name: str
    legal_name: Optional[str] = None
    registration_number: Optional[str] = None
    address: Optional[str] = None
    address_line1: Optional[str] = None  # ADD THIS LINE
    address_line2: Optional[str] = None
    country: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    website: Optional[str] = None
    logo_url: Optional[str] = None
    timezone: Optional[str] = None
    currency: Optional[str] = None
    fiscal_year_start: Optional[str] = None
    fiscal_year_end: Optional[str] = None
    language: Optional[str] = None
    date_format: Optional[str] = None
    created_by: Optional[EmailStr] = None
    updated_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    type: Optional[str] = None                  
    establishedYear: Optional[str] = None          
    organizationSize: Optional[str] = None         
    postalCode: Optional[str] = None
    countryCode: Optional[str] = None
    stateProvince: Optional[str] = None
    city: Optional[str] = None

class OrganizationResponse(OrganizationBase):
    id: str
    domain_id: str
    email: str


class logo(BaseModel):
    logourl: Optional[str] = None