from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional

class SendOtpRequest(BaseModel):
    email: EmailStr
    domain_id: Optional[str] = None  

class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str
    domain_id: Optional[str] = None  

class ResendOtpRequest(BaseModel):
    email: EmailStr
    domain_id: Optional[str] = None 

class OTPResponse(BaseModel):
    message: str
    success: bool 
    access_token: Optional[str] = None  

class OTPRecord(BaseModel):
    email: EmailStr
    otp: str
    expires_at: datetime
    used: bool = False