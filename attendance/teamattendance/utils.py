# attendance/team/utils.py

from datetime import datetime
from typing import Dict, Any


# =====================================================
# STATUS CALCULATOR
# =====================================================
def calculate_status(attendance: Dict[str, Any]) -> str:
    """
    Decide attendance status
    """

    if not attendance:
        return "absent"

    if attendance.get("on_leave"):
        return "on_leave"

    check_in = attendance.get("check_in")

    if not check_in:
        return "absent"

    check_time = datetime.fromisoformat(check_in).time()

    if check_time > datetime.strptime("09:30", "%H:%M").time():
        return "late"

    return "present"


# =====================================================
# TEAM MEMBER FORMATTER
# =====================================================
def format_team_member(emp: Dict[str, Any], attendance: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert DB record → frontend format
    """

    return {
        "id": str(emp["_id"]),
        "employee_id": emp["employeeId"],
        "name": emp["name"],
        "designation": emp.get("designation"),
        "department": emp.get("department"),
        "status": calculate_status(attendance),
        "check_in": attendance.get("check_in") if attendance else None,
        "check_out": attendance.get("check_out") if attendance else None,
        "avatar_url": emp.get("avatar_url")
    }


# =====================================================
# TEAM STATS CALCULATOR
# =====================================================
def calculate_team_stats(counter: Dict[str, int]) -> Dict[str, Any]:
    """
    Final stats calculation
    """

    total = counter["total"]
    present = counter["present"]

    attendance_rate = round((present / total) * 100, 2) if total else 0

    return {
        "total_members": total,
        "present": present,
        "absent": counter["absent"],
        "late": counter["late"],
        "on_leave": counter["on_leave"],
        "attendance_rate": attendance_rate
    }


# =====================================================
# DEPARTMENT RATE CALCULATOR
# =====================================================
def calculate_department_rate(total: int, present: int) -> float:
    """
    Department attendance %
    """

    return round((present / total) * 100, 2) if total else 0