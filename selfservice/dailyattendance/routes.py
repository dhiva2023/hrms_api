# #C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\dailyattendance\routes.py
# from fastapi import APIRouter, Header, HTTPException, Query
# from typing import List, Optional
# from datetime import datetime, timezone
# from motor.motor_asyncio import AsyncIOMotorClient
# from jose import jwt, JWTError
# import os
# from datetime import datetime, timedelta
# from envconfig.settings import get_settings
# from globalmodels import APIResponse
# from datetime import datetime, timedelta
# from fastapi import HTTPException, Header

# settings = get_settings()
# router = APIRouter()

# # 🔐 JWT
# SECRET_KEY = "supersecretkey"
# ALGORITHM = "HS256"

# # 🗄️ Mongo
# MONGO_URI = settings.MONGO_URI
# client = AsyncIOMotorClient(MONGO_URI)


# # ─────────────────────────────
# # 🔧 COMMON FUNCTIONS (same as roles)
# # ─────────────────────────────

# def get_email_from_token(authorization: str) -> str:
#     if not authorization:
#         raise HTTPException(status_code=401, detail="Authorization header missing")

#     try:
#         token = authorization.split(" ")[1]
#         payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
#         email = payload.get("sub")
#         domain_id = payload.get("domain_id")

#         if not email:
#             raise HTTPException(status_code=401, detail="Invalid token")

#         return email, domain_id

#     except JWTError:
#         raise HTTPException(status_code=401, detail="Invalid token")


# def extract_domain(email: str):
#     return email.split("@")[1]


# def get_tenant_db(domain: str):
#     db_name = f"tenant__{domain.replace('.', '_')}"
#     return client[db_name]

# def serialize_mongo(doc):
#     doc["_id"] = str(doc["_id"])
#     if isinstance(doc.get("date"), datetime):
#         doc["date"] = doc["date"].isoformat()
#     return doc


# # ─────────────────────────────
# # 📥 GET DAILY ATTENDANCE
# # ─────────────────────────────

# @router.get("/attendance/daily")
# async def get_daily_attendance(
#     authorization: str = Header(None),
#     page: int = 1,
#     limit: int = 10,
#     month: int = Query(...),
#     year: int = Query(...),
#     status: Optional[str] = None,
#     search: Optional[str] = None,
#     sortBy: str = "date",
#     sortOrder: str = "desc"
# ):
#     email, domain_id = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)

#     collection = db["attendance"]

#     skip = (page - 1) * limit

#     # 🔍 Base Filter
#     query = {}

#     if status and status != "All":
#         query["status"] = status

#     if search:
#         query["day"] = {"$regex": search, "$options": "i"}

#     start_date = datetime(year, month, 1)
#     if month == 12:
#         end_date = datetime(year + 1, 1, 1)
#     else:
#         end_date = datetime(year, month + 1, 1)

#     query["date"] = {"$gte": start_date, "$lt": end_date}

#     final_query = {**query, "email": email}

#     sort_direction = -1 if sortOrder == "desc" else 1

#     cursor = collection.find(final_query) \
#         .sort(sortBy, sort_direction) \
#         .skip(skip) \
#         .limit(limit)

#     records = await cursor.to_list(length=limit)

#     records = [serialize_mongo(r) for r in records]

#     total_count = await collection.count_documents(final_query)

#     if not records:
#         return {
#             "records": [],
#             "totalCount": 0,
#             "totalPages": 0,
#             "is_punched_in": False,
#             "stats": {
#                 "total_working_days": 0,
#                 "present_days": 0,
#                 "late_days": 0,
#                 "leave_days": 0,
#                 "total_hours": 0,
#                 "average_hours": 0,
#                 "total_overtime": 0,
#                 "monthly_trend": 0,
#                 "compliance_rate": 0
#             }
#         }
    
#     present_days = len([r for r in records if r.get("status") == "present"])
#     late_days = len([r for r in records if r.get("status") == "late"])
#     leave_days = len([r for r in records if r.get("status") == "leave"])

#     total_hours = sum(r.get("total_hours", 0) for r in records)
#     total_overtime = sum(r.get("overtime_hours", 0) for r in records)

#     return {
#         "records": records,
#         "totalCount": total_count,
#         "totalPages": (total_count + limit - 1) // limit,
#         "is_punched_in": False,
#         "stats": {
#             "total_working_days": total_count,
#             "present_days": present_days,
#             "late_days": late_days,
#             "leave_days": leave_days,
#             "total_hours": total_hours,
#             "average_hours": round(total_hours / present_days, 2) if present_days > 0 else 0,
#             "total_overtime": total_overtime,
#             "monthly_trend": 5,   # placeholder
#             "compliance_rate": 90 # placeholder
#         }
#     }

# # ─────────────────────────────
# # ⏱️ PUNCH IN / OUT
# # ─────────────────────────────
# @router.post("/punch")
# async def punch_attendance(
#     data: dict,
#     authorization: str = Header(None)
# ):
#     email, domain_id = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)

#     collection = db["attendance"]

#     now = datetime.now()

#     start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
#     end_of_day = start_of_day + timedelta(days=1)

#     existing = await collection.find_one({
#         "email": email,
#         "date": {
#             "$gte": start_of_day,
#             "$lt": end_of_day
#         }
#     })

#     if data["type"] == "in":

#         if not existing:
#             # FIRST LOGIN OF THE DAY
#             await collection.insert_one({
#                 "id": str(now.timestamp()),
#                 "email": email,
#                 "date": now,
#                 "sessions": [{"in": now, "out": None}],
#                 "domain_id": domain_id,
#                 "status": "present",
#                 "total_hours": 0,
#                 "overtime_hours": 0,
#                 "location": {"longitude": data.get("longitude"), "latitude": data.get("latitude")},
#                 "day": now.strftime("%A"),
#                 "updated_at": now,
#                 "is_punched_in": True,
#                 "check_in": now,
#                 "check_out": None
#             })
#         else:
#             sessions = existing.get("sessions", [])

#             # Check if last session is still open
#             if sessions and sessions[-1]["out"] is None:
#                 raise HTTPException(status_code=400, detail="Already punched in")

#             # Add new session
#             sessions.append({"in": now, "out": None})

#             await collection.update_one(
#                 {"_id": existing["_id"]},
#                 {
#                     "$set": {
#                         "sessions": sessions,
#                         "updated_at": now,
#                         "status": "present",  # restore from half-day if needed
#                         "is_punched_in": True,
#                         "check_out": None,
#                     }
#                 }
#             )

#     else:
#         if not existing:
#             raise HTTPException(status_code=400, detail="No punch-in found")

#         sessions = existing.get("sessions", [])

#         if not sessions or sessions[-1]["out"] is not None:
#             raise HTTPException(status_code=400, detail="Already punched out")

#         # Close last session
#         sessions[-1]["out"] = now

#         # 🔥 Calculate total hours
#         total_seconds = 0
#         for s in sessions:
#             if s["out"]:
#                 total_seconds += (s["out"] - s["in"]).total_seconds()

#         total_hours = round(total_seconds / 3600, 2)

#         status = "present" if total_hours >= 8 else "leave" if total_hours < 1 else "half-day"

#         await collection.update_one(
#             {"_id": existing["_id"]},
#             {
#                 "$set": {
#                     "sessions": sessions,
#                     "check_out": now,
#                     "total_hours": total_hours,
#                     "status": status,
#                     "updated_at": now,
#                     "is_punched_in": False,
#                 }
#             }
#         )

#     return APIResponse(
#         success=True, 
#         message="Punch recorded successfully"
#     )

# # ─────────────────────────────
# # ❗ MISSED PUNCH
# # ─────────────────────────────

# @router.post("/attendance/missed-punch")
# async def missed_punch(
#     data: dict,
#     authorization: str = Header(None)
# ):
#     email = get_email_from_token(authorization)

#     return {
#         "message": f"Missed punch request submitted for {data['date']}"
#     }


# # ─────────────────────────────
# # 📤 EXPORT (CSV)
# # ─────────────────────────────

# from fastapi.responses import StreamingResponse
# import io
# import csv

# @router.get("/attendance/export")
# async def export_attendance(
#     authorization: str = Header(None),
#     month: int = Query(...),
#     year: int = Query(...)
# ):
#     email, domain_id = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)

#     collection = db["attendance"]

#     records = await collection.find({}, {"_id": 0}).to_list(length=1000)

#     output = io.StringIO()
#     writer = csv.DictWriter(output, fieldnames=records[0].keys())
#     writer.writeheader()
#     writer.writerows(records)

#     output.seek(0)

#     return StreamingResponse(output, media_type="text/csv", headers={
#         "Content-Disposition": "attachment; filename=attendance.csv"
#     })

# #C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\dailyattendance\routes.py
# from fastapi import APIRouter, Header, HTTPException, Query
# from typing import List, Optional
# from datetime import datetime, timezone
# from motor.motor_asyncio import AsyncIOMotorClient
# from jose import jwt, JWTError
# import os
# from datetime import datetime, timedelta
# from envconfig.settings import get_settings
# from globalmodels import APIResponse
# from datetime import datetime, timedelta , timezone  
# from fastapi import HTTPException, Header

# settings = get_settings()
# router = APIRouter()

# # 🔐 JWT
# SECRET_KEY = "supersecretkey"
# ALGORITHM = "HS256"

# # 🗄️ Mongo
# MONGO_URI = settings.MONGO_URI
# client = AsyncIOMotorClient(MONGO_URI)


# # ─────────────────────────────
# # 🔧 COMMON FUNCTIONS (same as roles)
# # ─────────────────────────────

# def get_email_from_token(authorization: str) -> str:
#     if not authorization:
#         raise HTTPException(status_code=401, detail="Authorization header missing")

#     try:
#         token = authorization.split(" ")[1]
#         payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
#         email = payload.get("sub")
#         domain_id = payload.get("domain_id")

#         if not email:
#             raise HTTPException(status_code=401, detail="Invalid token")

#         return email, domain_id

#     except JWTError:
#         raise HTTPException(status_code=401, detail="Invalid token")


# def extract_domain(email: str):
#     return email.split("@")[1]


# def get_tenant_db(domain: str):
#     db_name = f"tenant__{domain.replace('.', '_')}"
#     return client[db_name]

# def serialize_mongo(doc):
#     doc["_id"] = str(doc["_id"])
#     if isinstance(doc.get("date"), datetime):
#         doc["date"] = doc["date"].isoformat()
#     return doc


# # ─────────────────────────────
# # 📥 GET DAILY ATTENDANCE
# # ─────────────────────────────

# @router.get("/attendance/daily")
# async def get_daily_attendance(
#     authorization: str = Header(None),
#     page: int = 1,
#     limit: int = 10,
#     month: int = Query(...),
#     year: int = Query(...),
#     status: Optional[str] = None,
#     search: Optional[str] = None,
#     sortBy: str = "date",
#     sortOrder: str = "desc"
# ):
#     email, domain_id = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)
#     collection = db["attendance"]

#     skip = (page - 1) * limit

#     query = {}

#     if status and status != "All":
#         query["status"] = status

#     if search:
#         query["day"] = {"$regex": search, "$options": "i"}

#     # ✅ FIX: Use UTC-aware datetimes to match MongoDB stored values
#     start_date = datetime(year, month, 1, tzinfo=timezone.utc)
#     if month == 12:
#         end_date = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
#     else:
#         end_date = datetime(year, month + 1, 1, tzinfo=timezone.utc)

#     query["date"] = {"$gte": start_date, "$lt": end_date}

#     final_query = {**query, "email": email}

#     sort_direction = -1 if sortOrder == "desc" else 1

#     # ✅ FIX: sort by "date" field, not whatever sortBy says (sortBy from frontend can be arbitrary)
#     cursor = collection.find(final_query) \
#         .sort("date", sort_direction) \
#         .skip(skip) \
#         .limit(limit)

#     records = await cursor.to_list(length=limit)
#     records = [serialize_mongo(r) for r in records]

#     total_count = await collection.count_documents(final_query)

#     if not records:
#         return {
#             "records": [],
#             "totalCount": 0,
#             "totalPages": 0,
#             "is_punched_in": False,
#             "stats": {
#                 "total_working_days": 0,
#                 "present_days": 0,
#                 "absent_days": 0,
#                 "late_days": 0,
#                 "leave_days": 0,
#                 "total_hours": 0,
#                 "average_hours": 0,
#                 "total_overtime": 0,
#                 "monthly_trend": 0,
#                 "compliance_rate": 0
#             }
#         }

#     # ✅ FIX: Fetch ALL month records for accurate stats (not just current page)
#     all_month_records = await collection.find(final_query).to_list(length=1000)

#     present_days = len([r for r in all_month_records if r.get("status") == "present"])
#     late_days = len([r for r in all_month_records if r.get("status") == "late"])
#     leave_days = len([r for r in all_month_records if r.get("status") == "leave"])
#     absent_days = len([r for r in all_month_records if r.get("status") == "absent"])

#     total_hours = sum(r.get("total_hours", 0) for r in all_month_records)
#     total_overtime = sum(r.get("overtime_hours", 0) for r in all_month_records)

#     # ✅ FIX: Check is_punched_in from today's record
#     today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
#     today_end = today_start + timedelta(days=1)
#     today_record = await collection.find_one({
#         "email": email,
#         "date": {"$gte": today_start, "$lt": today_end}
#     })
#     is_punched_in = today_record.get("is_punched_in", False) if today_record else False

#     return {
#         "records": records,
#         "totalCount": total_count,
#         "totalPages": (total_count + limit - 1) // limit,
#         "is_punched_in": is_punched_in,   # ✅ now actually reflects real state
#         "stats": {
#             "total_working_days": total_count,
#             "present_days": present_days,
#             "absent_days": absent_days,
#             "late_days": late_days,
#             "leave_days": leave_days,
#             "total_hours": round(total_hours, 2),
#             "average_hours": round(total_hours / present_days, 2) if present_days > 0 else 0,
#             "total_overtime": round(total_overtime, 2),
#             "monthly_trend": 5,
#             "compliance_rate": round((present_days / total_count) * 100) if total_count > 0 else 0
#         }
#     }
# # ─────────────────────────────
# # ⏱️ PUNCH IN / OUT
# # ─────────────────────────────
# @router.post("/punch")
# async def punch_attendance(
#     data: dict,
#     authorization: str = Header(None)
# ):
#     email, domain_id = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)
#     collection = db["attendance"]

#     # ✅ UTC-aware now
#     now = datetime.now(timezone.utc)
#     start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
#     end_of_day = start_of_day + timedelta(days=1)

#     existing = await collection.find_one({
#         "email": email,
#         "date": {"$gte": start_of_day, "$lt": end_of_day}
#     })

#     # ✅ Helper: make any datetime UTC-aware safely
#     def make_aware(dt):
#         if dt is None:
#             return None
#         if isinstance(dt, datetime):
#             if dt.tzinfo is None:
#                 return dt.replace(tzinfo=timezone.utc)  # treat naive as UTC
#             return dt
#         return None

#     if data["type"] == "in":
#         if not existing:
#             await collection.insert_one({
#                 "id": str(now.timestamp()),
#                 "email": email,
#                 "date": now,
#                 "sessions": [{"in": now, "out": None}],
#                 "domain_id": domain_id,
#                 "status": "present",
#                 "total_hours": 0,
#                 "overtime_hours": 0,
#                 "location": {
#                     "longitude": data.get("longitude"),
#                     "latitude": data.get("latitude")
#                 },
#                 "day": now.strftime("%A"),
#                 "updated_at": now,
#                 "is_punched_in": True,
#                 "check_in": now,
#                 "check_out": None
#             })
#         else:
#             sessions = existing.get("sessions", [])

#             if sessions and sessions[-1]["out"] is None:
#                 raise HTTPException(status_code=400, detail="Already punched in")

#             sessions.append({"in": now, "out": None})

#             await collection.update_one(
#                 {"_id": existing["_id"]},
#                 {
#                     "$set": {
#                         "sessions": sessions,
#                         "updated_at": now,
#                         "status": "present",
#                         "is_punched_in": True,
#                         "check_out": None,
#                     }
#                 }
#             )

#     else:  # punch out
#         if not existing:
#             raise HTTPException(status_code=400, detail="No punch-in found")

#         sessions = existing.get("sessions", [])

#         if not sessions or sessions[-1]["out"] is not None:
#             raise HTTPException(status_code=400, detail="Already punched out")

#         # Close last session
#         sessions[-1]["out"] = now

#         # ✅ FIX: make_aware handles both naive (old records) and aware datetimes
#         total_seconds = 0
#         for s in sessions:
#             s_in  = make_aware(s.get("in"))
#             s_out = make_aware(s.get("out"))
#             if s_in and s_out:
#                 total_seconds += (s_out - s_in).total_seconds()

#         total_hours = round(total_seconds / 3600, 2)

#         # Work hour thresholds
#         if total_hours >= 8:
#             status = "present"
#         elif total_hours >= 4:
#             status = "half-day"
#         elif total_hours >= 1:
#             status = "late"
#         else:
#             status = "leave"

#         overtime_hours = round(max(0, total_hours - 8), 2)

#         await collection.update_one(
#             {"_id": existing["_id"]},
#             {
#                 "$set": {
#                     "sessions": sessions,
#                     "check_out": now,
#                     "total_hours": total_hours,
#                     "overtime_hours": overtime_hours,   # ✅ also save overtime
#                     "status": status,
#                     "updated_at": now,
#                     "is_punched_in": False,
#                 }
#             }
#         )

#     return APIResponse(
#         success=True,
#         message="Punch recorded successfully"
#     )
# # ─────────────────────────────
# # ❗ MISSED PUNCH
# # ─────────────────────────────

# @router.post("/attendance/missed-punch")
# async def missed_punch(
#     data: dict,
#     authorization: str = Header(None)
# ):
#     email = get_email_from_token(authorization)

#     return {
#         "message": f"Missed punch request submitted for {data['date']}"
#     }


# # ─────────────────────────────
# # 📤 EXPORT (CSV)
# # ─────────────────────────────

# from fastapi.responses import StreamingResponse
# import io
# import csv

# @router.get("/attendance/export")
# async def export_attendance(
#     authorization: str = Header(None),
#     month: int = Query(...),
#     year: int = Query(...)
# ):
#     email, domain_id = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)

#     collection = db["attendance"]

#     records = await collection.find({}, {"_id": 0}).to_list(length=1000)

#     output = io.StringIO()
#     writer = csv.DictWriter(output, fieldnames=records[0].keys())
#     writer.writeheader()
#     writer.writerows(records)

#     output.seek(0)

#     return StreamingResponse(output, media_type="text/csv", headers={
#         "Content-Disposition": "attachment; filename=attendance.csv"
#     })


from fastapi import APIRouter, Header, HTTPException, Query
from typing import Optional
from datetime import datetime, timedelta, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from jose import jwt, JWTError
from envconfig.settings import get_settings
from globalmodels import APIResponse
from fastapi.responses import StreamingResponse
import io
import csv

settings = get_settings()
router = APIRouter()

SECRET_KEY = "supersecretkey"
ALGORITHM = "HS256"
MONGO_URI = settings.MONGO_URI
client = AsyncIOMotorClient(MONGO_URI)


# ─────────────────────────────
# 🔧 HELPERS
# ─────────────────────────────

def get_email_from_token(authorization: str):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")
    try:
        token = authorization.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        domain_id = payload.get("domain_id")
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token")
        return email, domain_id
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


def extract_domain(email: str):
    return email.split("@")[1]


def get_tenant_db(domain: str):
    return client[f"tenant__{domain.replace('.', '_')}"]


def to_utc(val) -> Optional[datetime]:
    """
    Safely convert any datetime value to UTC-aware datetime.
    Motor returns naive datetimes even for UTC-stored values.
    This handles: None, naive datetime, aware datetime, ISO string.
    """
    if val is None:
        return None
    if isinstance(val, str):
        val = val.replace("Z", "+00:00")
        try:
            val = datetime.fromisoformat(val)
        except ValueError:
            return None
    if isinstance(val, datetime):
        if val.tzinfo is None:
            # Motor stripped timezone — MongoDB always stores UTC, so this is UTC
            return val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc)
    return None


def serialize_doc(doc: dict) -> dict:
    """Convert MongoDB doc to JSON-safe dict with UTC ISO strings."""
    doc["_id"] = str(doc["_id"])
    for field in ["date", "check_in", "check_out", "updated_at"]:
        v = to_utc(doc.get(field))
        doc[field] = v.isoformat() if v else None
    sessions = doc.get("sessions", [])
    for s in sessions:
        s["in"]  = to_utc(s.get("in")).isoformat()  if to_utc(s.get("in"))  else None
        s["out"] = to_utc(s.get("out")).isoformat() if to_utc(s.get("out")) else None
    return doc


# ─────────────────────────────
# 📥 GET DAILY ATTENDANCE
# ─────────────────────────────

@router.get("/attendance/daily")
async def get_daily_attendance(
    authorization: str = Header(None),
    page: int = 1,
    limit: int = 10,
    month: int = Query(...),
    year: int = Query(...),
    status: Optional[str] = None,
    search: Optional[str] = None,
    sortBy: str = "date",
    sortOrder: str = "desc"
):
    email, domain_id = get_email_from_token(authorization)
    db = get_tenant_db(extract_domain(email))
    collection = db["attendance"]

    skip = (page - 1) * limit
    query: dict = {}

    if status and status != "All":
        query["status"] = status
    if search:
        query["day"] = {"$regex": search, "$options": "i"}

    start_date = datetime(year, month, 1, tzinfo=timezone.utc)
    end_date   = datetime(year + 1, 1, 1, tzinfo=timezone.utc) if month == 12 \
                 else datetime(year, month + 1, 1, tzinfo=timezone.utc)

    query["date"] = {"$gte": start_date, "$lt": end_date}
    final_query = {**query, "email": email}

    sort_dir = -1 if sortOrder == "desc" else 1
    cursor  = collection.find(final_query).sort("date", sort_dir).skip(skip).limit(limit)
    records = await cursor.to_list(length=limit)
    records = [serialize_doc(r) for r in records]

    total_count = await collection.count_documents(final_query)

    empty_stats = {
        "total_working_days": 0, "present_days": 0, "absent_days": 0,
        "late_days": 0, "leave_days": 0, "wfh_days": 0,
        "total_hours": 0, "average_hours": 0, "total_overtime": 0,
        "monthly_trend": 0, "compliance_rate": 0
    }

    if not records:
        return {"records": [], "totalCount": 0, "totalPages": 0,
                "is_punched_in": False, "stats": empty_stats}

    all_records = await collection.find(final_query).to_list(length=1000)

    present_days = sum(1 for r in all_records if r.get("status") == "present")
    late_days    = sum(1 for r in all_records if r.get("status") == "late")
    leave_days   = sum(1 for r in all_records if r.get("status") == "leave")
    absent_days  = sum(1 for r in all_records if r.get("status") == "absent")
    wfh_days     = sum(1 for r in all_records if r.get("status") == "wfh")
    total_hours  = sum(r.get("total_hours", 0) for r in all_records)
    total_ovt    = sum(r.get("overtime_hours", 0) for r in all_records)

    today_start  = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_end    = today_start + timedelta(days=1)
    today_record = await collection.find_one({
        "email": email,
        "date": {"$gte": today_start, "$lt": today_end}
    })
    is_punched_in = today_record.get("is_punched_in", False) if today_record else False

    return {
        "records": records,
        "totalCount": total_count,
        "totalPages": (total_count + limit - 1) // limit,
        "is_punched_in": is_punched_in,
        "stats": {
            "total_working_days": total_count,
            "present_days": present_days,
            "absent_days": absent_days,
            "late_days": late_days,
            "leave_days": leave_days,
            "wfh_days": wfh_days,
            "total_hours": round(total_hours, 2),
            "average_hours": round(total_hours / present_days, 2) if present_days else 0,
            "total_overtime": round(total_ovt, 2),
            "monthly_trend": 5,
            "compliance_rate": round((present_days / total_count) * 100) if total_count else 0
        }
    }


# ─────────────────────────────
# ⏱️ PUNCH IN / OUT
# ─────────────────────────────

@router.post("/punch")
async def punch_attendance(
    data: dict,
    authorization: str = Header(None)
):
    email, domain_id = get_email_from_token(authorization)
    db = get_tenant_db(extract_domain(email))
    collection = db["attendance"]

    now          = datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day   = start_of_day + timedelta(days=1)

    existing = await collection.find_one({
        "email": email,
        "date": {"$gte": start_of_day, "$lt": end_of_day}
    })

    punch_type = data.get("type")

    # ── PUNCH IN ──────────────────────────────────────────────────────────────
    if punch_type == "in":
        if not existing:
            await collection.insert_one({
                "id": str(now.timestamp()),
                "email": email,
                "date": now,
                "sessions": [{"in": now, "out": None}],
                "domain_id": domain_id,
                "status": "present",
                "total_hours": 0,
                "overtime_hours": 0,
                "location": {
                    "longitude": data.get("longitude", ""),
                    "latitude":  data.get("latitude",  "")
                },
                "day": now.strftime("%A"),
                "updated_at": now,
                "is_punched_in": True,
                "check_in": now,
                "check_out": None
            })
        else:
            sessions = existing.get("sessions", [])
            if sessions and sessions[-1].get("out") is None:
                raise HTTPException(status_code=400, detail="Already punched in")
            # $push is atomic — no read-modify-write race condition
            await collection.update_one(
                {"_id": existing["_id"]},
                {
                    "$push": {"sessions": {"in": now, "out": None}},
                    "$set":  {
                        "updated_at": now,
                        "status": "present",
                        "is_punched_in": True,
                        "check_out": None,
                    }
                }
            )

    # ── PUNCH OUT ─────────────────────────────────────────────────────────────
    elif punch_type == "out":
        if not existing:
            raise HTTPException(status_code=400, detail="No punch-in found for today")

        raw_sessions = existing.get("sessions", [])

        if not raw_sessions or raw_sessions[-1].get("out") is not None:
            raise HTTPException(status_code=400, detail="Already punched out")

        # ✅ KEY FIX: use to_utc() on every session datetime before arithmetic
        # Motor always returns naive datetimes from MongoDB nested arrays
        total_seconds = 0
        for i, s in enumerate(raw_sessions):
            s_in  = to_utc(s.get("in"))
            # For the last (open) session, use current time as checkout
            s_out = now if i == len(raw_sessions) - 1 else to_utc(s.get("out"))

            if s_in and s_out:
                diff = (s_out - s_in).total_seconds()
                if diff > 0:
                    total_seconds += diff

        total_hours    = round(total_seconds / 3600, 2)
        overtime_hours = round(max(0, total_hours - 8), 2)

        if total_hours >= 8:
            att_status = "present"
        elif total_hours >= 4:
            att_status = "half-day"
        elif total_hours >= 1:
            att_status = "late"
        else:
            att_status = "leave"

        # ✅ arrayFilters targets only the session where out is None
        await collection.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "sessions.$[open].out": now,
                    "check_out":     now,
                    "total_hours":   total_hours,
                    "overtime_hours": overtime_hours,
                    "status":        att_status,
                    "updated_at":    now,
                    "is_punched_in": False,
                }
            },
            array_filters=[{"open.out": None}]
        )

    else:
        raise HTTPException(status_code=400, detail="Invalid punch type. Use 'in' or 'out'")

    return APIResponse(success=True, message="Punch recorded successfully")


# ─────────────────────────────
# ❗ MISSED PUNCH
# ─────────────────────────────

@router.post("/missed-punch")
async def missed_punch(
    data: dict,
    authorization: str = Header(None)
):
    email, domain_id = get_email_from_token(authorization)
    db = get_tenant_db(extract_domain(email))
    collection = db["missed_punch_requests"]

    await collection.insert_one({
        "email":          email,
        "domain_id":      domain_id,
        "date":           data.get("date"),
        "type":           data.get("type"),
        "reason":         data.get("reason", "Forgot to punch"),
        "requested_time": datetime.now(timezone.utc),
        "status":         "pending"
    })

    return {"success": True, "message": f"Missed punch request submitted for {data.get('date')}"}


# ─────────────────────────────
# 📤 EXPORT (CSV)
# ─────────────────────────────

@router.get("/attendance/export")
async def export_attendance(
    authorization: str = Header(None),
    month: int = Query(...),
    year: int = Query(...)
):
    email, domain_id = get_email_from_token(authorization)
    db = get_tenant_db(extract_domain(email))
    collection = db["attendance"]

    start_date = datetime(year, month, 1, tzinfo=timezone.utc)
    end_date   = datetime(year + 1, 1, 1, tzinfo=timezone.utc) if month == 12 \
                 else datetime(year, month + 1, 1, tzinfo=timezone.utc)

    records = await collection.find(
        {"email": email, "date": {"$gte": start_date, "$lt": end_date}},
        {"_id": 0, "sessions": 0}
    ).to_list(length=1000)

    if not records:
        raise HTTPException(status_code=404, detail="No records found for export")

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=records[0].keys())
    writer.writeheader()
    writer.writerows(records)
    output.seek(0)

    return StreamingResponse(output, media_type="text/csv", headers={
        "Content-Disposition": f"attachment; filename=attendance_{year}_{month}.csv"
    })