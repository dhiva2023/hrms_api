from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional

class TrialSignup(BaseModel):
    firstName: str
    lastName: str
    companyName: str
    email: EmailStr
    mobile: str                     
    countryCode: str                
    agreeTerms: bool
    industryType: Optional[str] = None
    designation: Optional[str] = None
    domain: Optional[str] = None
    domain_id: Optional[str] = None  
    created_at: datetime = Field(default_factory=datetime.utcnow)

class TrialResponse(BaseModel):
    id: str
    trial_start: datetime
    trial_end: datetime
    domain_id: str  
    message: str