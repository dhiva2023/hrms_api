from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DesignationBase(BaseModel):
    name: Optional[str] = None
    grade: Optional[str] = None
    reports_to: Optional[str] = Field(None, alias="reportsTo")
    is_active: Optional[bool] = Field(None, alias="isActive")

    class Config:
        populate_by_name = True
        from_attributes = True


class DesignationResponse(DesignationBase):
    id: str
    domain_id: str
    email: str
    created_at: datetime
    updated_at: datetime
    is_active: bool = True 

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}
