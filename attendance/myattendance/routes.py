# # selfservice/attendance/routes.py
# from fastapi import APIRouter, Query, Depends, Request
# from fastapi import Header
# from fastapi import APIRouter, Depends, Query
# from fastapi.responses import StreamingResponse
# from datetime import datetime
# from bson import ObjectId
# import csv
# import io
# from motor.motor_asyncio import AsyncIOMotorClient
# from envconfig.settings import get_settings
# from datetime import datetime
# from fastapi import APIRouter, HTTPException
# from jose import jwt, JWTError
# from datetime import datetime, timezone
# import pytz

# settings = get_settings()
# SECRET_KEY = settings.JWT_SECRET
# ALGORITHM = settings.JWT_ALGORITHM

# router = APIRouter()

# MONGO_URI = settings.MONGO_URI
# router = APIRouter()
# _mongo_client = AsyncIOMotorClient(MONGO_URI)
# client = AsyncIOMotorClient(MONGO_URI)

# # =========================
# # DB CONNECTION
# # =========================
# def get_db():
#     client = AsyncIOMotorClient("mongodb://localhost:27017")
#     return client["hrms"]

# async def get_tenant_db(request: Request):
#     db = _mongo_client[request.state.tenant]
#     return db


# # =========================
# # DUMMY AUTH (for testing)
# # =========================
# async def get_current_user(authorization: str = Header(None)):
#     if not authorization:
#         raise HTTPException(status_code=401, detail="Authorization header missing")

#     try:
#         token = authorization.split(" ")[1]  # Bearer <token>
#         payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

#         email = payload.get("sub")  # usually stored in 'sub'
#         domain_id = payload.get("domain_id")
#         if not email:
#             raise HTTPException(status_code=401, detail="Invalid token payload")

#         return {"email": email, "domain_id": domain_id}

#     except JWTError:
#         raise HTTPException(status_code=401, detail="Invalid token")


# # ======================================================
# # GET RECENT ATTENDANCE
# # /attendance?limit=10&sort=date:desc
# # ======================================================
# @router.get("")
# async def get_attendance(
#     limit: int = Query(10),
#     sort: str = Query("date:desc"),
#     db=Depends(get_db),
#     user=Depends(get_current_user)
# ):

#     sort_field, sort_order = sort.split(":")
#     direction = -1 if sort_order == "desc" else 1

#     cursor = (
#         db.attendance.find({"employeeId": user["employeeId"]})
#         .sort(sort_field, direction)
#         .limit(limit)
#     )

#     records = []

#     async for doc in cursor:
#         doc["id"] = str(doc["_id"])
#         del doc["_id"]
#         records.append(doc)

#     return {
#         "data": {
#             "records": records
#         }
#     }

# @router.get("/fetch-monthly-attendance")
# async def fetch_attendance(
#     year: int = Query(...),
#     month: int = Query(...),
#     db=Depends(get_tenant_db),
#     user=Depends(get_current_user)
# ):
#     start, end = get_month_range(year, month)

#     cursor = db['attendance'].find({
#         "email": user["email"],
#         "timestamp": {
#             "$gte": start,
#             "$lt": end
#         }
#     })

#     records = []

#     async for doc in cursor:
#         doc["id"] = str(doc["_id"])
#         del doc["_id"]
#         records.append(doc)

#     return {
#         "data": {
#             "records": records
#         }
#     }

# # ======================================================
# # GET ATTENDANCE STATS
# # /attendance/stats
# # ======================================================
# @router.get("/stats")
# async def get_attendance_stats(
#     db=Depends(get_tenant_db),
#     user=Depends(get_current_user)
# ):
#     records = db.attendance.find({"employeeId": user["employeeId"]})

#     present = 0
#     absent = 0
#     late = 0
#     halfDay = 0
#     total = 0

#     async for r in records:
#         total += 1
#         if r["status"] == "present":
#             present += 1
#         elif r["status"] == "absent":
#             absent += 1
#         elif r["status"] == "late":
#             late += 1
#         elif r["status"] == "halfDay":
#             halfDay += 1

#     percentage = round((present / total) * 100, 2) if total else 0

#     return {
#         "data": {
#             "present": present,
#             "absent": absent,
#             "late": late,
#             "halfDay": halfDay,
#             "totalDays": total,
#             "percentage": percentage,
#             "totalWorkingDays": total,
#             "month": datetime.utcnow().strftime("%B"),
#             "averageHours": "8h"
#         }
#     }


# IST = pytz.timezone("Asia/Kolkata")

# import datetime as dt

# def get_month_range(year: int, month: int):
#     # ✅ Start of month (UTC)
#     start_utc = dt.datetime(year, month, 1, 0, 0, 0, tzinfo=dt.timezone.utc)

#     # ✅ Start of next month (UTC)
#     if month == 12:
#         end_utc = dt.datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
#     else:
#         end_utc = dt.datetime(year, month + 1, 1, 0, 0, 0, tzinfo=dt.timezone.utc)

#     return start_utc, end_utc

# # ======================================================
# # GET MONTHLY ATTENDANCE
# # /attendance/monthly
# # ======================================================
# @router.get("/monthly")
# async def get_monthly_attendance(
#     month: str | None = None,
#     db=Depends(get_db),
#     user=Depends(get_current_user)
# ):

#     query = {"employeeId": user["employeeId"]}

#     if month:
#         query["month"] = month

#     cursor = db.attendance.find(query)

#     records = []

#     async for doc in cursor:
#         doc["id"] = str(doc["_id"])
#         del doc["_id"]
#         records.append(doc)

#     availableMonths = await db.attendance.distinct("month")

#     return {
#         "data": {
#             "month": month or datetime.utcnow().strftime("%B"),
#             "year": str(datetime.utcnow().year),
#             "records": records,
#             "availableMonths": availableMonths
#         }
#     }


# # ======================================================
# # EXPORT CSV
# # /attendance/export
# # ======================================================
# @router.get("/export")
# async def export_attendance(
#     db=Depends(get_db),
#     user=Depends(get_current_user)
# ):

#     cursor = db.attendance.find({"employeeId": user["employeeId"]})

#     output = io.StringIO()
#     writer = csv.writer(output)

#     writer.writerow([
#         "Date", "Status", "Check In", "Check Out", "Hours"
#     ])

#     async for doc in cursor:
#         writer.writerow([
#             doc.get("date"),
#             doc.get("status"),
#             doc.get("check_in"),
#             doc.get("check_out"),
#             doc.get("total_hours"),
#         ])

#     output.seek(0)

#     return StreamingResponse(
#         iter([output.getvalue()]),
#         media_type="text/csv",
#         headers={"Content-Disposition": "attachment; filename=attendance.csv"}
#     )


from fastapi import APIRouter, Query, Depends, Request, Header, HTTPException
from fastapi.responses import StreamingResponse
from datetime import datetime, timezone
import datetime as dt
from bson import ObjectId
import csv
import io
import pytz
from motor.motor_asyncio import AsyncIOMotorClient
from envconfig.settings import get_settings
from jose import jwt, JWTError
 
settings = get_settings()
SECRET_KEY = settings.JWT_SECRET
ALGORITHM  = settings.JWT_ALGORITHM
MONGO_URI  = settings.MONGO_URI
 
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
 
IST = pytz.timezone("Asia/Kolkata")
 
# =========================
# DB
# =========================
async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db
 
# =========================
# AUTH — extracts email + domain_id from JWT
# =========================
async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")
    try:
        token   = authorization.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email     = payload.get("sub")
        domain_id = payload.get("domain_id")
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return {"email": email, "domain_id": domain_id}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
 
# =========================
# HELPERS
# =========================
def get_month_range(year: int, month: int):
    start_utc = dt.datetime(year, month, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
    if month == 12:
        end_utc = dt.datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
    else:
        end_utc = dt.datetime(year, month + 1, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
    return start_utc, end_utc
 
def doc_to_record(doc: dict) -> dict:
    """Normalize a raw MongoDB attendance doc for the frontend."""
    doc["id"] = str(doc["_id"])
    del doc["_id"]
 
    # check_in / check_out may be datetime objects — convert to ISO string
    for field in ("check_in", "check_out", "date", "updated_at"):
        val = doc.get(field)
        if isinstance(val, datetime):
            doc[field] = val.isoformat()
 
    # total_hours comes as float from DB → cast to string for frontend type
    if "total_hours" in doc and doc["total_hours"] is not None:
        doc["total_hours"] = str(round(doc["total_hours"], 2))
 
    # remove fields the frontend doesn't need (optional, keeps payload clean)
    doc.pop("sessions", None)
    doc.pop("location", None)
 
    return doc
 
# =============================================================
# ⚠️  IMPORTANT: specific routes MUST come before the root ""
# =============================================================
 
# ── GET /attendance/stats ─────────────────────────────────────
@router.get("/stats")
async def get_attendance_stats(
    db=Depends(get_tenant_db),
    user=Depends(get_current_user)
):
    """
    Returns aggregated counts for the logged-in employee
    filtered by their email AND domain_id.
    """
    query = {
        "email":     user["email"],
        "domain_id": user["domain_id"],
    }
 
    present = absent = late = halfDay = total = 0
 
    async for r in db.attendance.find(query):
        total += 1
        s = r.get("status", "")
        if s == "present":  present  += 1
        elif s == "absent": absent   += 1
        elif s == "late":   late     += 1
        elif s == "halfDay":halfDay  += 1
 
    percentage = round((present / total) * 100, 2) if total else 0
 
    return {
        "data": {
            "present":         present,
            "absent":          absent,
            "late":            late,
            "halfDay":         halfDay,
            "totalDays":       total,
            "percentage":      percentage,
            "totalWorkingDays":total,
            "month":           datetime.utcnow().strftime("%B"),
            "averageHours":    "8h",
        }
    }
 
# ── GET /attendance/fetch-monthly-attendance ──────────────────
@router.get("/fetch-monthly-attendance")
async def fetch_monthly_attendance(
    year:  int = Query(...),
    month: int = Query(...),
    db=Depends(get_tenant_db),
    user=Depends(get_current_user)
):
    """
    Returns all attendance records for the given month/year
    for the logged-in employee (matched by email + domain_id).
    """
    start, end = get_month_range(year, month)
 
    query = {
        "email":     user["email"],
        "domain_id": user["domain_id"],
        "date": {"$gte": start, "$lt": end},
    }
 
    records = []
    async for doc in db.attendance.find(query).sort("date", -1):
        records.append(doc_to_record(doc))
 
    return {
        "data": {
            "month":   str(month),
            "year":    str(year),
            "records": records,
            # availableMonths not needed here; handled by /stats or a separate endpoint
        }
    }
 
# ── GET /attendance  (recent, must be LAST) ───────────────────
@router.get("")
async def get_attendance(
    limit: int    = Query(10),
    sort:  str    = Query("date:desc"),
    db=Depends(get_tenant_db),
    user=Depends(get_current_user)
):
    """
    Returns the N most recent attendance records for the
    logged-in employee, matched by email + domain_id.
    """
    sort_field, sort_order = sort.split(":")
    direction = -1 if sort_order == "desc" else 1
 
    query = {
        "email":     user["email"],
        "domain_id": user["domain_id"],
    }
 
    records = []
    async for doc in (
        db.attendance.find(query)
        .sort(sort_field, direction)
        .limit(limit)
    ):
        records.append(doc_to_record(doc))
 
    return {"data": {"records": records}}
 
# ── GET /attendance/export ────────────────────────────────────
@router.get("/export")
async def export_attendance(
    db=Depends(get_tenant_db),
    user=Depends(get_current_user)
):
    query = {
        "email":     user["email"],
        "domain_id": user["domain_id"],
    }
 
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Status", "Check In", "Check Out", "Hours"])
 
    async for doc in db.attendance.find(query).sort("date", -1):
        rec = doc_to_record(doc)
        writer.writerow([
            rec.get("date"),
            rec.get("status"),
            rec.get("check_in"),
            rec.get("check_out"),
            rec.get("total_hours"),
        ])
 
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=attendance.csv"},
    )