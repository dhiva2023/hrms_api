# #C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\dailyattendance\models.py
# from pydantic import BaseModel, Field
# from typing import Optional, List
# from datetime import datetime


# # ─────────────────────────────
# # 📄 ATTENDANCE RECORD
# # ─────────────────────────────

# class AttendanceRecord(BaseModel):
#     id: str
#     date: datetime
#     day: str

#     check_in: Optional[datetime] = None
#     check_out: Optional[datetime] = None

#     total_hours: float = 0
#     regular_hours: float = 0
#     overtime_hours: float = 0

#     status: str  # present | absent | late | leave | etc
#     shift_name: Optional[str] = None
#     location: Optional[str] = "Office"

#     late_by_minutes: Optional[int] = None
#     early_by_minutes: Optional[int] = None

#     break_duration: Optional[int] = 0
#     approved_by: Optional[str] = None
#     notes: Optional[str] = None


# # ─────────────────────────────
# # 📊 STATS MODEL
# # ─────────────────────────────

# class AttendanceStats(BaseModel):
#     total_working_days: int = 0
#     present_days: int = 0
#     absent_days: int = 0
#     late_days: int = 0
#     leave_days: int = 0
#     wfh_days: int = 0

#     total_hours: float = 0
#     average_hours: float = 0
#     total_overtime: float = 0

#     monthly_trend: int = 0
#     compliance_rate: int = 0


# # ─────────────────────────────
# # 📦 RESPONSE MODEL
# # ─────────────────────────────

# class AttendanceResponse(BaseModel):
#     records: List[AttendanceRecord]
#     totalCount: int
#     totalPages: int
#     is_punched_in: bool
#     stats: AttendanceStats


# # ─────────────────────────────
# # ⏱️ PUNCH MODEL
# # ─────────────────────────────

# class PunchRequest(BaseModel):
#     type: str  # "in" | "out"
#     timestamp: datetime
#     location: Optional[str] = "Office"
#     device_info: Optional[str] = None


# # ─────────────────────────────
# # ❗ MISSED PUNCH
# # ─────────────────────────────

# class MissedPunchRequest(BaseModel):
#     date: str
#     type: str  # check-in | check-out
#     reason: Optional[str] = None
#     requested_time: Optional[datetime] = None

#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\dailyattendance\models.py
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ─────────────────────────────
# 📄 ATTENDANCE RECORD
# ─────────────────────────────

class AttendanceRecord(BaseModel):
    id: str
    date: datetime
    day: str

    check_in: Optional[datetime] = None
    check_out: Optional[datetime] = None

    total_hours: float = 0
    regular_hours: float = 0
    overtime_hours: float = 0

    status: str  # present | absent | late | leave | etc
    shift_name: Optional[str] = None
    location: Optional[str] = "Office"

    late_by_minutes: Optional[int] = None
    early_by_minutes: Optional[int] = None

    break_duration: Optional[int] = 0
    approved_by: Optional[str] = None
    notes: Optional[str] = None


# ─────────────────────────────
# 📊 STATS MODEL
# ─────────────────────────────

class AttendanceStats(BaseModel):
    total_working_days: int = 0
    present_days: int = 0
    absent_days: int = 0
    late_days: int = 0
    leave_days: int = 0
    wfh_days: int = 0

    total_hours: float = 0
    average_hours: float = 0
    total_overtime: float = 0

    monthly_trend: int = 0
    compliance_rate: int = 0


# ─────────────────────────────
# 📦 RESPONSE MODEL
# ─────────────────────────────

class AttendanceResponse(BaseModel):
    records: List[AttendanceRecord]
    totalCount: int
    totalPages: int
    is_punched_in: bool
    stats: AttendanceStats


# ─────────────────────────────
# ⏱️ PUNCH MODEL
# ─────────────────────────────

class PunchRequest(BaseModel):
    type: str  # "in" | "out"
    timestamp: datetime
    location: Optional[str] = "Office"
    device_info: Optional[str] = None


# ─────────────────────────────
# ❗ MISSED PUNCH
# ─────────────────────────────

class MissedPunchRequest(BaseModel):
    date: str
    type: str  # check-in | check-out
    reason: Optional[str] = None
    requested_time: Optional[datetime] = None