#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\dashboard\routes.py
# dashboard/routes.py
# dashboard/routes.py
from bson import ObjectId
from fastapi import APIRouter, Depends, Request, HTTPException
from datetime import datetime, timedelta
from .utils import get_tenant_db_from_request
from envconfig.settings import get_settings
from motor.motor_asyncio import AsyncIOMotorClient
from globalmodels import UserModel

settings = get_settings()

MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

router = APIRouter()

def serialize_mongo(data):
    if isinstance(data, list):
        return [serialize_mongo(item) for item in data]

    if isinstance(data, dict):
        new_data = {}
        for key, value in data.items():
            if key == "_id":
                new_data["id"] = str(value)
            else:
                new_data[key] = serialize_mongo(value)
        return new_data
        
    if isinstance(data, ObjectId):
        return str(data)

    if isinstance(data, datetime):
        return data.isoformat()

    return data


async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

async def auth(request: Request):
    try:
        domain_id, email = await get_tenant_db_from_request(
            request.headers.get("Authorization", "")
        )
        return domain_id, email
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


# ─────────────────────────────────────────────────────────────────
# 📊 GET /hrmsapi/dashboard/stats
# ─────────────────────────────────────────────────────────────────
@router.get("/stats")
def get_stats(request: Request):
    try:
        user, db = auth(request)
        emp_id = user["user_id"]
        now = datetime.utcnow()

        pending_tasks = db["tasks"].count_documents({
            "assignee_id": emp_id,
            "status": {"$in": ["pending", "in-progress"]}
        })
        pending_approvals = db["leave_requests"].count_documents({
            "approver_id": emp_id,
            "status": "pending"
        })
        upcoming_events = db["events"].count_documents({
            "date": {"$gte": now, "$lte": now + timedelta(days=30)}
        })
        active_projects = db["projects"].count_documents({
            "members": emp_id,
            "status": "active"
        })
        unread_messages = db["notifications"].count_documents({
            "recipient_id": emp_id,
            "read": False
        })

        # Team attendance rate
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        emp = db["employees"].find_one({"_id": emp_id})
        dept = emp.get("department") if emp else None
        team_attendance_rate = 0.0
        if dept:
            team_ids = [e["_id"] for e in db["employees"].find(
                {"department": dept, "status": "active"}, {"_id": 1}
            )]
            team_size = len(team_ids)
            if team_size > 0:
                present_today = db["attendance"].count_documents({
                    "employee_id": {"$in": team_ids},
                    "date": {"$gte": today_start, "$lt": today_end},
                    "status": {"$in": ["present", "late", "half-day"]}
                })
                team_attendance_rate = round((present_today / team_size) * 100, 1)

        return {
            "success": True,
            "data": {
                "pending_tasks": pending_tasks,
                "upcoming_events": upcoming_events,
                "unread_messages": unread_messages,
                "pending_approvals": pending_approvals,
                "active_projects": active_projects,
                "team_attendance_rate": team_attendance_rate
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load stats: {str(e)}")


# ─────────────────────────────────────────────────────────────────
# 👤 GET /hrmsapi/dashboard/user/profile
# ─────────────────────────────────────────────────────────────────
@router.get("/user/profile")
async def get_profile(request: Request, db=Depends(get_tenant_db)):
    try:
        domain_id, email = await auth(request)
        users = await db["employees"].find_one({"official_email": email, "is_active": True})
        serialized_user = serialize_mongo(users)

        return UserModel(**serialized_user)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Profile error: {str(e)}")


# ─────────────────────────────────────────────────────────────────
# 🕒 GET /hrmsapi/dashboard/attendance
# ─────────────────────────────────────────────────────────────────
@router.get("/attendance")
def get_attendance(request: Request):
    try:
        user, db = auth(request)
        emp_id = user["user_id"]
        now = datetime.utcnow()

        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        rec = db["attendance"].find_one({
            "employee_id": emp_id,
            "date": {"$gte": today_start, "$lt": today_end}
        })

        month_records = list(db["attendance"].find({
            "employee_id": emp_id,
            "date": {"$gte": month_start, "$lt": today_end}
        }))

        total_days = sum(
            1 for i in range(1, now.day + 1)
            if datetime(now.year, now.month, i).weekday() < 5
        )

        present  = sum(1 for r in month_records if r.get("status") == "present")
        absent   = sum(1 for r in month_records if r.get("status") == "absent")
        late     = sum(1 for r in month_records if r.get("status") == "late")
        half_day = sum(1 for r in month_records if r.get("status") == "half-day")
        worked_days = round(
            sum(r.get("working_hours", 0) for r in month_records) / 8, 1
        )

        last_punch = None
        if rec:
            if rec.get("check_out_time"):
                last_punch = {"time": rec["check_out_time"].isoformat(), "type": "out",
                              "location": rec.get("location", "Office")}
            elif rec.get("check_in_time"):
                last_punch = {"time": rec["check_in_time"].isoformat(), "type": "in",
                              "location": rec.get("location", "Office")}

        return {
            "success": True,
            "data": {
                "today_status": rec.get("status", "absent") if rec else "absent",
                "check_in_time":  rec["check_in_time"].isoformat()  if rec and rec.get("check_in_time")  else None,
                "check_out_time": rec["check_out_time"].isoformat() if rec and rec.get("check_out_time") else None,
                "working_hours":  rec.get("working_hours", 0)  if rec else 0,
                "overtime_hours": rec.get("overtime_hours", 0) if rec else 0,
                "this_month": {
                    "present": present, "absent": absent, "late": late,
                    "half_day": half_day, "total_days": total_days, "worked_days": worked_days
                },
                "weekly_trend": {"change": 0, "direction": "up"},
                "last_punch": last_punch
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Attendance error: {str(e)}")


# ─────────────────────────────────────────────────────────────────
# 📅 GET /hrmsapi/dashboard/attendance/calendar?month=2025-02
# ─────────────────────────────────────────────────────────────────
@router.get("/attendance/calendar")
def get_attendance_calendar(request: Request, month: str = None):
    try:
        user, db = auth(request)
        emp_id = user["user_id"]

        if month:
            year, mon = map(int, month.split("-"))
        else:
            now = datetime.utcnow()
            year, mon = now.year, now.month

        month_start = datetime(year, mon, 1)
        month_end   = datetime(year + 1, 1, 1) if mon == 12 else datetime(year, mon + 1, 1)

        records = list(db["attendance"].find({
            "employee_id": emp_id,
            "date": {"$gte": month_start, "$lt": month_end}
        }))

        record_map = {
            r["date"].strftime("%Y-%m-%d"): {"status": r.get("status", "absent"), "hours": r.get("working_hours", 0)}
            for r in records if isinstance(r.get("date"), datetime)
        }

        calendar = []
        current = month_start
        while current < month_end:
            date_str = current.strftime("%Y-%m-%d")
            is_future  = current > datetime.utcnow()
            is_weekend = current.weekday() >= 5

            if is_future:
                status = "future"
            elif is_weekend:
                status = "weekend"
            elif date_str in record_map:
                status = record_map[date_str]["status"] 
            else:
                status = "absent"

            calendar.append({
                "date": date_str,
                "status": status,
                "hours": record_map.get(date_str, {}).get("hours", 0)
            })
            current += timedelta(days=1)

        return {"success": True, "data": {"calendar": calendar}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calendar error: {str(e)}")


# ─────────────────────────────────────────────────────────────────
# ⏱ POST /hrmsapi/dashboard/attendance/punch
# ✅ FIX: must be async def to use await request.json()
# ─────────────────────────────────────────────────────────────────
@router.post("/attendance/punch")
async def punch_in_out(request: Request):
    try:
        user, db = auth(request)
        emp_id = user["user_id"]

        # ✅ FIX: await directly — no asyncio.get_event_loop() needed
        body = await request.json()
        punch_type = body.get("type", "in")
        location   = body.get("location", "Office")
        timestamp  = datetime.utcnow()

        today_start = timestamp.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end   = today_start + timedelta(days=1)

        existing = db["attendance"].find_one({
            "employee_id": emp_id,
            "date": {"$gte": today_start, "$lt": today_end}
        })

        if punch_type == "in":
            if existing:
                db["attendance"].update_one(
                    {"_id": existing["_id"]},
                    {"$set": {"check_in_time": timestamp, "status": "present", "location": location}}
                )
            else:
                db["attendance"].insert_one({
                    "employee_id": emp_id,
                    "date": today_start,
                    "check_in_time": timestamp,
                    "check_out_time": None,
                    "status": "present",
                    "working_hours": 0,
                    "overtime_hours": 0,
                    "location": location
                })
        else:  # punch out
            if existing and existing.get("check_in_time"):
                hours_worked = (timestamp - existing["check_in_time"]).total_seconds() / 3600
                db["attendance"].update_one(
                    {"_id": existing["_id"]},
                    {"$set": {
                        "check_out_time": timestamp,
                        "working_hours":  round(hours_worked, 2),
                        "overtime_hours": round(max(0, hours_worked - 8), 2)
                    }}
                )

        return {"success": True, "message": f"Punched {punch_type} successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Punch error: {str(e)}")