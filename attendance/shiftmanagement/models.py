# from pydantic import BaseModel
# from typing import Optional

# class ShiftCreate(BaseModel):
#     name: str
#     code: str
#     start_time: str
#     end_time: str
#     break_duration: int
#     shift_category: str
#     description: Optional[str] = None
#     department_id: str
#     max_capacity: Optional[int] = None
#     is_active: bool

# deekseek
from pydantic import BaseModel
from typing import Optional

class ShiftCreate(BaseModel):
    name: str
    code: str
    start_time: str
    end_time: str
    break_duration: int
    shift_category: str
    description: Optional[str] = None
    department_id: str
    max_capacity: Optional[int] = None
    is_active: bool

# Add this for update operations
class ShiftUpdate(ShiftCreate):
    pass  # Same fields as create for now