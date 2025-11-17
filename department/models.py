# models.py
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

class DepartmentBase(BaseModel):
    name: Optional[str] = Field(None, min_length=2)
    head: Optional[str] = Field(None, min_length=1)
    dept_email: Optional[EmailStr] = None
    parent: Optional[str] = None
    code: Optional[str] = Field(None, min_length=2)
    is_active: Optional[bool] = True

    class Config:
        extra = "ignore"
        populate_by_name = True

class DepartmentResponse(BaseModel):
    id: str
    name: str
    head: str
    dept_email: EmailStr
    code: str
    parent: Optional[str] = None
    is_active: bool = True
    domain_id: str
    admin_email: EmailStr
    created_at: datetime
    updated_at: datetime

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}