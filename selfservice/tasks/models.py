# selfservice/tasks/models.py

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ===============================
# Subtask Model
# ===============================
class SubTask(BaseModel):
    title: str
    required: bool = True
    completed: bool = False


# ===============================
# Assignee Model
# ===============================
class Assignee(BaseModel):
    name: str
    id: str
    avatar: Optional[str] = None


# ===============================
# Task Create Model
# ===============================
class TaskCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    project: Optional[str] = None
    priority: str = Field("medium")
    dueDate: str
    estimatedHours: Optional[int] = 0
    tags: Optional[List[str]] = []
    subtasks: Optional[List[SubTask]] = []


# ===============================
# Task Bulk Complete
# ===============================
class TaskBulkComplete(BaseModel):
    taskIds: List[str]


# ===============================
# Task Response Model
# ===============================
class TaskResponse(BaseModel):
    id: str

    title: str
    description: Optional[str]

    category: Optional[str]
    project: Optional[str]

    status: str
    priority: str

    dueDate: str

    assignee: Assignee

    createdBy: str

    createdAt: datetime
    updatedAt: datetime

    estimatedHours: Optional[int] = 0
    actualHours: Optional[int] = 0

    progress: int

    tags: Optional[List[str]] = []

    attachments: int
    comments: int

    isOverdue: Optional[bool] = False
    daysRemaining: Optional[int] = 0

    subtasks: Optional[dict] = {
        "completed": 0,
        "total": 0
    }

    class Config:
        from_attributes = True