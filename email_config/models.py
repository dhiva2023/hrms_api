# models/email_config.py
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

from email_config.schemas import EmailConfigBase


class EmailConfigCreate(BaseModel):
    display_name: str
    email_from_address: EmailStr
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    auth_type: str
    reply_to_address: Optional[EmailStr] = None  

class EmailConfigCreate(EmailConfigBase):
    smtp_password: str
    reply_to_address: Optional[EmailStr] = None  

class EmailConfigResponse(EmailConfigBase):
    id: str
    domain_id: str
    admin_email: EmailStr
    created_at: datetime
    updated_at: datetime
    smtp_password_enc: str  

    class Config:
        from_attributes = True