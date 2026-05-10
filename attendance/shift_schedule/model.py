from pydantic import BaseModel
from typing import Optional
from datetime import time
from pydantic import BaseModel, Field
from typing import Optional

class ShiftScheduleCreate(BaseModel):
    priority: str
    reason: Optional[str] = None
    shift_type: Optional[str] = Field(None, alias="shiftType")
    is_approved: Optional[bool] = Field(None, alias="isApproved")
    employee_id: str = Field(..., alias="employeeId")
    domain_id: str = Field(..., alias="domainId")
    email: str
    from_date: Optional[str] = Field(None, alias="fromDate")
    to_date: Optional[str] = Field(None, alias="toDate")

    class Config:
        populate_by_name = True

class ShiftScheduleResponse(ShiftScheduleCreate):
    id: str