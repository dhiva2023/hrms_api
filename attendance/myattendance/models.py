# # selfservice/attendance/models.py

# from pydantic import BaseModel, Field
# from typing import Optional, List


# # ======================================================
# # ATTENDANCE RECORD MODEL
# # ======================================================
# class AttendanceRecord(BaseModel):

#     id: str

#     date: str
#     status: str = Field(..., description="present | absent | late | halfDay | holiday | weekend")

#     check_in: Optional[str] = None
#     check_out: Optional[str] = None
#     total_hours: Optional[str] = None

#     notes: Optional[str] = None
#     regularized: bool = False


# # ======================================================
# # ATTENDANCE STATS MODEL
# # ======================================================
# class AttendanceStats(BaseModel):

#     present: int
#     absent: int
#     late: int
#     halfDay: int

#     totalDays: int
#     percentage: float
#     totalWorkingDays: int

#     month: str
#     averageHours: str


# # ======================================================
# # MONTHLY ATTENDANCE MODEL
# # ======================================================
# class MonthlyAttendance(BaseModel):

#     month: str
#     year: str

#     records: List[AttendanceRecord]
#     availableMonths: Optional[List[str]] = []


# # ======================================================
# # GENERIC RESPONSE MODELS (OPTIONAL)
# # ======================================================
# class AttendanceListResponse(BaseModel):
#     data: dict


# class AttendanceStatsResponse(BaseModel):
#     data: AttendanceStats


# class MonthlyAttendanceResponse(BaseModel):
#     data: MonthlyAttendance

 
from pydantic import BaseModel, Field
from typing import Optional, List
 
 
# ======================================================
# ATTENDANCE RECORD MODEL
# ======================================================
class AttendanceRecord(BaseModel):
 
    id: str
 
    date: str
    status: str = Field(..., description="present | absent | late | halfDay | holiday | weekend")
 
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    total_hours: Optional[str] = None
 
    notes: Optional[str] = None
    regularized: bool = False
 
 
# ======================================================
# ATTENDANCE STATS MODEL
# ======================================================
class AttendanceStats(BaseModel):
 
    present: int
    absent: int
    late: int
    halfDay: int
 
    totalDays: int
    percentage: float
    totalWorkingDays: int
 
    month: str
    averageHours: str
 
 
# ======================================================
# MONTHLY ATTENDANCE MODEL
# ======================================================
class MonthlyAttendance(BaseModel):
 
    month: str
    year: str
 
    records: List[AttendanceRecord]
    availableMonths: Optional[List[str]] = []
 
 
# ======================================================
# GENERIC RESPONSE MODELS (OPTIONAL)
# ======================================================
class AttendanceListResponse(BaseModel):
    data: dict
 
 
class AttendanceStatsResponse(BaseModel):
    data: AttendanceStats
 
 
class MonthlyAttendanceResponse(BaseModel):
    data: MonthlyAttendance