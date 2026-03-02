#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\dashboard\models.py
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class DashboardStats(BaseModel):
    pending_tasks: int
    upcoming_events: int
    unread_messages: int
    pending_approvals: int
    active_projects: int
    team_attendance_rate: float


class UserProfile(BaseModel):
    id: str
    name: str
    role: str
    employee_id: Optional[str]
    department: Optional[str]
    avatar: Optional[str]
    email: str
    reporting_manager: Optional[str]
    join_date: Optional[datetime]
    employment_type: Optional[str]
    location: Optional[str]


class AttendanceSummary(BaseModel):
    present: int
    absent: int
    late: int
    half_day: int
    total_days: int
    worked_days: float


class AttendanceResponse(BaseModel):
    today_status: str
    check_in_time: Optional[datetime]
    check_out_time: Optional[datetime]
    working_hours: float
    overtime_hours: float
    this_month: AttendanceSummary