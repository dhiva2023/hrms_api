
#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\forms\models.py
from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import datetime
from bson import ObjectId

# Field Types
FieldType = Literal["text", "number", "date", "dropdown", "textarea", "file"]


class FormField(BaseModel):
    id: str
    label: str
    type: FieldType
    required: bool = False
    options: Optional[List[str]] = None


class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    category: str
    description: Optional[str] = ""
    requiresApproval: bool = False
    mandatorySubmission: bool = False
    defaultDueDays: int = Field(default=7, ge=1, le=365)
    fields: List[FormField]


class BulkApproveRequest(BaseModel):
    formIds: List[str]


class FormDocument(BaseModel):
    id: str = Field(alias="_id")

    name: str
    category: str
    status: Literal[
        "Not Started", "In Progress", "Submitted",
        "Pending Review", "Approved", "Completed", "Rejected"
    ] = "Not Started"

    lastModified: Optional[str] = None
    dueDate: Optional[str] = None
    progress: int = 0
    description: str = ""
    priority: Literal["high", "medium", "low"] = "medium"

    employeeName: str
    employeeId: str
    department: str

    assignedDate: str
    submittedDate: Optional[str] = None

    isOverdue: bool = False
    daysRemaining: Optional[int] = None

    formLink: Optional[str] = None
    reviewer: Optional[str] = None
    reviewerNotes: Optional[str] = None
    formTemplateId: Optional[str] = None

    createdAt: datetime
    updatedAt: datetime

    class Config:
        populate_by_name = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }


class FormListResponse(BaseModel):
    forms: List[FormDocument]
    totalPages: int
    totalCount: int
    page: int
    limit: int