# attendance/team/models.py

from pydantic import BaseModel, Field
from typing import Optional, Literal


# =====================================================
# TEAM MEMBER MODEL
# =====================================================
class TeamMemberModel(BaseModel):
    id: str
    employee_id: str
    name: str
    designation: Optional[str] = None
    department: Optional[str] = None
    status: Literal["present", "absent", "late", "on_leave"]
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    avatar_url: Optional[str] = None


# =====================================================
# TEAM LIST RESPONSE
# =====================================================
class TeamAttendanceResponse(BaseModel):
    data: list[TeamMemberModel]


# =====================================================
# TEAM STATS MODEL
# =====================================================
class TeamStatsModel(BaseModel):
    total_members: int
    present: int
    absent: int
    late: int
    on_leave: int
    attendance_rate: float


class TeamStatsResponse(BaseModel):
    data: TeamStatsModel


# =====================================================
# DEPARTMENT STATS MODEL
# =====================================================
class DepartmentStatModel(BaseModel):
    id: str
    name: str
    total: int
    present: int
    rate: float
    trend: Literal["up", "down", "same"]


class DepartmentStatsResponse(BaseModel):
    data: list[DepartmentStatModel]