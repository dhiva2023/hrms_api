# models.py
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class OrgRole(BaseModel):
    id: str = Field(..., description="Unique role identifier (e.g. 'engineer')")
    name: str
    description: Optional[str] = ""
    userCount: int = 0
    isDefault: bool = False
    permissions: List[str] = []
    color: str
    createdAt: datetime

class RoleList(BaseModel):
    roles: List[OrgRole]

class Config:
    populate_by_name = True
    