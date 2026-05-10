from pydantic import BaseModel, Field
from typing import Optional
from typing import List, Optional, Literal

class Members(BaseModel):
    employee_id: str
    status: Literal["pending", "accepted", "rejected", "failed"]

class TeamCreateSchema(BaseModel):
    teamRole: str
    reason: Optional[str] = None
    expectedStartDate: str
    durationType: str
    endDate: Optional[str] = None
    projectName: str
    priority: str
    members: Optional[List[Members]] = None

class TeamFetchSchema(BaseModel):
    id: str
    teamRole: str
    reason: Optional[str] = None
    expectedStartDate: str
    durationType: str
    endDate: Optional[str] = None
    projectName: str
    priority: str
    members: Optional[List[Members]] = None
    review: Optional[Literal["pending", "approved", "rejected"]]