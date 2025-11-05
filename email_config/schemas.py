from pydantic import BaseModel, EmailStr
from typing import Optional

class EmailConfigBase(BaseModel):
    display_name: str
    email_from_address: EmailStr
    reply_to_address: Optional[EmailStr] = None
    smtp_host: str
    smtp_port: int
    smtp_username: str
    auth_type: str
    verification_status: bool = False

class EmailConfigCreate(EmailConfigBase):
    smtp_password: str

class EmailConfigResponse(EmailConfigBase):
     id: str

     class Config:
        from_attributes = True  
