# attendance/team/routes.py

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
from collections import defaultdict

router = APIRouter(prefix="/attendance", tags=["Team Attendance"])


# ======================================================
# DB CONNECTION
# ======================================================
def get_db():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    return client["hrms"]


# ======================================================
# DUMMY AUTH (replace later JWT)
# ======================================================
async def get_current_user():
    return {
        "employeeId": "MGR001",
        "department": "IT"
    }


# ======================================================
# TEAM ATTENDANCE LIST
# ======================================================
@router.get("/team")
async def get_team_attendance(
    date: str = Query(...),
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    selected_date = datetime.strptime(date, "%Y-%m-%d").date()

    employees = db.employees.find({"department": user["department"]})
    attendance_collection = db.attendance

    results = []

    async for emp in employees:

        attendance = await attendance_collection.find_one({
            "employeeId": emp["employeeId"],
            "date": selected_date.isoformat()
        })

        status = "absent"
        check_in = None
        check_out = None

        if attendance:
            check_in = attendance.get("check_in")
            check_out = attendance.get("check_out")

            if attendance.get("on_leave"):
                status = "on_leave"
            elif check_in:
                check_time = datetime.fromisoformat(check_in).time()
                if check_time > datetime.strptime("09:30", "%H:%M").time():
                    status = "late"
                else:
                    status = "present"

        results.append({
            "id": str(emp["_id"]),
            "employee_id": emp["employeeId"],
            "name": emp["name"],
            "designation": emp.get("designation"),
            "department": emp["department"],
            "status": status,
            "check_in": check_in,
            "check_out": check_out,
            "avatar_url": emp.get("avatar_url")
        })

    return {"data": results}


# ======================================================
# TEAM STATS
# ======================================================
@router.get("/team-stats")
async def get_team_stats(
    date: str = Query(...),
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    selected_date = datetime.strptime(date, "%Y-%m-%d").date()

    employees = db.employees.find({"department": user["department"]})
    attendance_collection = db.attendance

    total = present = absent = late = on_leave = 0

    async for emp in employees:

        total += 1

        attendance = await attendance_collection.find_one({
            "employeeId": emp["employeeId"],
            "date": selected_date.isoformat()
        })

        if not attendance:
            absent += 1
            continue

        if attendance.get("on_leave"):
            on_leave += 1
            continue

        if attendance.get("check_in"):
            check_time = datetime.fromisoformat(attendance["check_in"]).time()

            if check_time > datetime.strptime("09:30", "%H:%M").time():
                late += 1
            else:
                present += 1
        else:
            absent += 1

    attendance_rate = round((present / total) * 100, 2) if total else 0

    return {
        "data": {
            "total_members": total,
            "present": present,
            "absent": absent,
            "late": late,
            "on_leave": on_leave,
            "attendance_rate": attendance_rate
        }
    }


# ======================================================
# DEPARTMENT STATS
# ======================================================
@router.get("/department-stats")
async def get_department_stats(
    date: str = Query(...),
    db=Depends(get_db)
):

    selected_date = datetime.strptime(date, "%Y-%m-%d").date()

    employees = db.employees.find()
    attendance_collection = db.attendance

    dept_map = defaultdict(lambda: {
        "total": 0,
        "present": 0
    })

    async for emp in employees:

        dept = emp.get("department", "Others")
        dept_map[dept]["total"] += 1

        attendance = await attendance_collection.find_one({
            "employeeId": emp["employeeId"],
            "date": selected_date.isoformat()
        })

        if attendance and attendance.get("check_in"):
            dept_map[dept]["present"] += 1

    result = []

    for dept, stats in dept_map.items():

        rate = round((stats["present"] / stats["total"]) * 100, 2) if stats["total"] else 0

        result.append({
            "id": dept.lower().replace(" ", "_"),
            "name": dept,
            "total": stats["total"],
            "present": stats["present"],
            "rate": rate,
            "trend": "same"  # later calculate
        })

    return {"data": result}