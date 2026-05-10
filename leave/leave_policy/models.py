from pydantic import BaseModel
from typing import Optional
from datetime import date

# ------------------ Sub Models ------------------

class Accrual(BaseModel):
    days_per_year: int
    frequency: str
    pro_rated: bool
    start_month: int


class Limits(BaseModel):
    max_consecutive_days: int
    max_per_year: int
    min_notice_days: int
    requires_approval: bool
    approval_levels: int
    allow_backdated: bool


class CarryForward(BaseModel):
    allowed: bool
    max_days: int
    expiry_months: int
    expiry_date: Optional[date]
    forfeit_unused: bool


class Documentation(BaseModel):
    medical_proof_required: bool
    medical_proof_after_days: int
    supporting_doc_required: bool
    allow_half_day: bool
    allow_remote_work: bool
    allow_weekends: bool
    allow_holidays: bool


class Advanced(BaseModel):
    gender_specific: str
    min_service_days: int
    max_accrual_balance: Optional[int]
    auto_approve_for_days: int
    entitlement_basis: str
    leave_cycle: str


# ------------------ Main Model ------------------

class LeavePolicy(BaseModel):
    id: Optional[str] = None
    name: str
    code: str
    description: Optional[str]
    color: str
    status: str

    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    created_by: Optional[str] = None

    accrual: Accrual
    limits: Limits
    carry_forward: CarryForward
    documentation: Documentation
    advanced: Advanced