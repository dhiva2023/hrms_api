#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\signup\models.py
from pydantic import BaseModel, EmailStr, Field, validator
from datetime import datetime
from typing import Optional
import re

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

class SignupModel(BaseModel):
    countryCode: str
    firstName: str
    lastName: str
    companyName: str
    email: EmailStr
    mobile: str
    agreeTerms: bool
    industryType: str
    designation: str
    country: str
    trial_start: Optional[str] = None
    trial_end: Optional[str] = None
    domain_id: Optional[str] = None

    @validator('firstName', 'lastName', 'companyName')
    def name_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError('Field cannot be empty')
        return v.strip()

    @validator('mobile')
    def mobile_must_be_valid(cls, v):
        if not v.replace('+', '').replace(' ', '').isdigit():
            raise ValueError('Mobile number must contain only digits and optional +')
        return v

    @validator('designation')
    def designation_must_be_valid(cls, v):
        if v and not re.match(r"^[a-zA-Z0-9\s&()-]{1,100}$", v):
            raise ValueError('Invalid designation format')
        return v

class TrialResponse(BaseModel):
    id: str
    trial_start: datetime
    trial_end: datetime
    domain_id: str  
    message: str
    
class VerificationResponse(BaseModel):
    status: str
    message: str
    email: str
    domain_id: str
    access_token: str
    email_verified: bool

class ResendVerificationResponse(BaseModel):
    status: str
    message: str

class VerificationStatusResponse(BaseModel):
    email: str
    email_verified: bool
    status: str
    verified_at: Optional[datetime] = None