# selfservice/letters/models.py

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


# -----------------------------
# Letter Request Model
# -----------------------------
class LetterRequest(BaseModel):
    letterType: str = Field(..., description="Type of letter requested")
    purpose: str = Field(..., description="Purpose of the letter")
    addressedTo: Optional[str] = None
    additionalInfo: Optional[str] = None

    priority: Optional[str] = Field(
        "medium",
        description="Priority level (low, medium, high)"
    )

    urgency: Optional[str] = Field(
        "normal",
        description="Urgency level"
    )

    approver: Optional[str] = None
    estimatedTime: Optional[str] = None


# -----------------------------
# Letter Response Model
# -----------------------------
class LetterResponse(BaseModel):

    id: str

    name: str
    type: str
    description: Optional[str]

    status: str
    priority: Optional[str]

    requestedDate: str
    actionedOn: Optional[str]

    approver: Optional[str]

    employeeName: str
    employeeId: str
    department: Optional[str]

    additionalInfo: Optional[str] = None
    urgency: Optional[str] = None

    createdAt: Optional[str]
    updatedAt: Optional[str]

    class Config:
        from_attributes = True


# -----------------------------
# Letters List Response
# -----------------------------
class LetterListResponse(BaseModel):

    letters: List[LetterResponse]

    page: int
    limit: int
    totalCount: int
    totalPages: int


# -----------------------------
# Export Response
# -----------------------------
class ExportResponse(BaseModel):

    filename: str
    message: str


# -----------------------------
# Stats Model (Optional)
# -----------------------------
class LetterStats(BaseModel):

    total: int
    pending: int
    approved: int
    rejected: int
    generated: int
    urgent: int

 # -----------------------------
# Update Letter
# -----------------------------
class LetterUpdate(BaseModel):
    purpose: Optional[str] = None
    addressedTo: Optional[str] = None
    additionalInfo: Optional[str] = None
    priority: Optional[str] = None
    urgency: Optional[str] = None


# -----------------------------
# Bulk Action
# -----------------------------
class LetterBulkAction(BaseModel):
    letterIds: List[str]


# -----------------------------
# Create Letter
# -----------------------------
class LetterCreate(BaseModel):
    letterType: str
    purpose: str
    addressedTo: Optional[str] = None
    additionalInfo: Optional[str] = None
    priority: Optional[str] = "medium"
    urgency: Optional[str] = "normal"   