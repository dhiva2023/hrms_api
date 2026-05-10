from typing import Optional, Dict
from pydantic import BaseModel


class ReimbursementModel(BaseModel):
    category: str
    amount: str
    date: str
    description: Optional[str] = ""
    # receipt: Optional[Dict] = {}