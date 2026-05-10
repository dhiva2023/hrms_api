from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import date, datetime


# 📊 Leave Balance
class LeaveBalance(BaseModel):
    leave_type: str
    total: int
    used: int
    available: int


# 📜 Leave History
class LeaveHistory(BaseModel):
    id: str
    leave_type: str
    start_date: datetime
    end_date: datetime
    days: int
    status: str  # pending | approved | rejected
    applied_date: datetime


# 🔁 Carry Forward
class CarryForward(BaseModel):
    leave_type: str
    carried_from_previous: int
    current_year_allocation: int
    total_available: int
    expiry_date: datetime


# 📝 Apply Leave
class ApplyLeaveRequest(BaseModel):
    email: EmailStr
    emp_id: str
    leave_type: str
    start_date: date
    end_date: date
    reason: str