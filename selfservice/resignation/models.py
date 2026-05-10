# selfservice/resignation/models.py

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from bson import ObjectId


class ResignationCreate(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)
    lastWorkingDay: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    additionalDetails: Optional[str] = None
    noticePeriod: str = "60 days"


class ResignationUpdate(BaseModel):
    status: Optional[str] = None
    comments: Optional[str] = None
    reviewDate: Optional[str] = None
    approver: Optional[str] = None


class ResignationResponse(BaseModel):
    id: str
    reason: str
    requestedDate: str
    noticePeriod: str
    lastWorkingDay: str
    status: str

    approver: Optional[str] = None
    attachment: Optional[str] = None
    submittedDate: str
    reviewDate: Optional[str] = None
    comments: Optional[str] = None

    employeeId: str
    employeeName: Optional[str]

    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None


class ResignationWithdrawRequest(BaseModel):
    requestIds: list[str]