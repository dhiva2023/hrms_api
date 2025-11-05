from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional

class TrialSignup(BaseModel):
    firstName: str
    lastName: str
    companyName: str
    email: EmailStr
    mobile: str                     # ✅ phone number only
    countryCode: str                # ✅ country dialing code, e.g., "+1", "+91"
    agreeTerms: bool
    industryType: Optional[str] = None
    designation: Optional[str] = None
    domain: Optional[str] = None
    domain_id: Optional[str] = None  # random ID for each domain
    created_at: datetime = Field(default_factory=datetime.utcnow)

class TrialResponse(BaseModel):
    id: str
    trial_start: datetime
    trial_end: datetime
    domain_id: str  # ✅ Added: Explicitly return domain_id for frontend redirect
    message: str