from pydantic import BaseModel

class LeaveEntry(BaseModel):
    employee_id: str
    employee_name: str
    employee_email: str
    leave_type: str
    from_date: str
    to_date: str
    reason: str