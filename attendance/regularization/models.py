# selfservice/attendance/regularizations/models.py

from pydantic import BaseModel, Field
from typing import Optional, Literal


# ======================================================
# COMMON STATUS + TYPE
# ======================================================

RegularizationType = Literal[
    "late-entry",
    "early-exit",
    "missed-punch",
    "incorrect-hours",
    "other"
]

RegularizationStatus = Literal[
    "pending",
    "approved",
    "rejected",
    "cancelled"
]


# ======================================================
# DB → FRONTEND RESPONSE MODEL
# ======================================================
class RegularizationRequestModel(BaseModel):

    id: str

    date: str
    type: RegularizationType
    reason: str

    status: RegularizationStatus
    submitted_on: str

    actual_check_in: Optional[str] = None
    actual_check_out: Optional[str] = None

    regular_check_in: Optional[str] = None
    regular_check_out: Optional[str] = None

    notes: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None


# ======================================================
# SUBMIT MODEL (POST)
# ======================================================
class RegularizationSubmitModel(BaseModel):

    date: str = Field(..., example="2026-03-06")
    type: RegularizationType
    reason: str

    actual_check_in: Optional[str] = None
    actual_check_out: Optional[str] = None

    regular_check_in: Optional[str] = None
    regular_check_out: Optional[str] = None


# ======================================================
# UPDATE MODEL (PUT)
# ======================================================
class RegularizationUpdateModel(BaseModel):

    request_id: str

    date: str
    type: RegularizationType
    reason: str

    actual_check_in: Optional[str] = None
    actual_check_out: Optional[str] = None

    regular_check_in: Optional[str] = None
    regular_check_out: Optional[str] = None


# ======================================================
# STATS MODEL
# ======================================================
class RegularizationStatsModel(BaseModel):

    total_requests: int
    pending: int
    approved: int
    rejected: int
    cancelled: int

    this_month: int
    approval_rate: float


# ======================================================
# STANDARD RESPONSES
# ======================================================
class SuccessResponseModel(BaseModel):

    success: bool = True
    data: Optional[dict] = None


class FailResponseModel(BaseModel):

    success: bool = False
    message: str