# #C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\dailyattendance\utils.py
# from jose import jwt, JWTError
# from fastapi import HTTPException
# from motor.motor_asyncio import AsyncIOMotorClient
# from datetime import datetime
# import os
# import uuid
# from envconfig.settings import get_settings

# settings = get_settings()

# # 🔐 JWT CONFIG
# SECRET_KEY = "supersecretkey"
# ALGORITHM = "HS256"

# # 🗄️ MONGO
# MONGO_URI = settings.MONGO_URI
# client = AsyncIOMotorClient(MONGO_URI)


# # ─────────────────────────────
# # 🔐 AUTH HELPERS
# # ─────────────────────────────

# def get_email_from_token(authorization: str) -> str:
#     if not authorization:
#         raise HTTPException(status_code=401, detail="Authorization header missing")

#     try:
#         token = authorization.split(" ")[1]
#         payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

#         email = payload.get("sub")

#         if not email:
#             raise HTTPException(status_code=401, detail="Invalid token payload")

#         return email

#     except JWTError:
#         raise HTTPException(status_code=401, detail="Invalid token")


# # ─────────────────────────────
# # 🌐 TENANT HELPERS
# # ─────────────────────────────

# def extract_domain(email: str) -> str:
#     return email.split("@")[1]


# def get_tenant_db_name(domain: str) -> str:
    
#     return f"tenant__{domain.replace('.', '_')}"


# def get_tenant_db(domain: str):
#     return client[get_tenant_db_name(domain)]


# def get_collection(domain: str, name: str):
#     return get_tenant_db(domain)[name]


# def get_user_context(authorization: str):
#     email = get_email_from_token(authorization)
#     domain = extract_domain(email)
#     db = get_tenant_db(domain)

#     return {
#         "email": email,
#         "domain": domain,
#         "db": db
#     }


# # ─────────────────────────────
# # 📅 DATE HELPERS
# # ─────────────────────────────

# def get_today_date():
#     return datetime.now()


# def get_today_only():
#     """Only date part (for matching)"""
#     return datetime.now().date()


# def get_month_range(year: int, month: int):
#     start = datetime(year, month, 1)

#     if month == 12:
#         end = datetime(year + 1, 1, 1)
#     else:
#         end = datetime(year, month + 1, 1)

#     return start, end


# def get_day_name(date: datetime):
#     return date.strftime("%A")


# # ─────────────────────────────
# # ⏱️ ATTENDANCE CALCULATION
# # ─────────────────────────────

# def calculate_total_hours(check_in: datetime, check_out: datetime) -> float:
#     if not check_in or not check_out:
#         return 0

#     diff = check_out - check_in
#     hours = diff.total_seconds() / 3600

#     return round(hours, 2)


# def calculate_overtime(total_hours: float, standard_hours: float = 8) -> float:
#     if total_hours > standard_hours:
#         return round(total_hours - standard_hours, 2)
#     return 0


# # ─────────────────────────────
# # 🧾 RECORD BUILDER
# # ─────────────────────────────

# def build_attendance_record(email: str, data: dict):
#     now = get_today_date()

#     return {
#         "id": str(uuid.uuid4()),
#         "email": email,
#         "date": now,
#         "day": get_day_name(now),

#         "check_in": now if data["type"] == "in" else None,
#         "check_out": None,

#         "total_hours": 0,
#         "regular_hours": 0,
#         "overtime_hours": 0,

#         "status": "present",
#         "shift_name": "General",
#         "location": data.get("location", "Office"),

#         "late_by_minutes": 0,
#         "early_by_minutes": 0,
#         "break_duration": 0,

#         "approved_by": None,
#         "notes": None
#     }


# def update_checkout(existing_record: dict):
#     now = get_today_date()

#     total_hours = calculate_total_hours(existing_record["check_in"], now)
#     overtime = calculate_overtime(total_hours)

#     return {
#         "check_out": now,
#         "total_hours": total_hours,
#         "overtime_hours": overtime,
#         "regular_hours": min(total_hours, 8)
#     }


# # ─────────────────────────────
# # 📊 STATS CALCULATOR
# # ─────────────────────────────

# def calculate_stats(records: list):
#     total_days = len(records)

#     present = len([r for r in records if r["status"] == "present"])
#     absent = len([r for r in records if r["status"] == "absent"])
#     late = len([r for r in records if r["status"] == "late"])
#     leave = len([r for r in records if r["status"] == "leave"])

#     total_hours = sum([r.get("total_hours", 0) for r in records])
#     overtime = sum([r.get("overtime_hours", 0) for r in records])

#     avg_hours = round(total_hours / total_days, 2) if total_days > 0 else 0

#     compliance = int((present / total_days) * 100) if total_days > 0 else 0

#     return {
#         "total_working_days": total_days,
#         "present_days": present,
#         "absent_days": absent,
#         "late_days": late,
#         "leave_days": leave,
#         "wfh_days": 0,

#         "total_hours": total_hours,
#         "average_hours": avg_hours,
#         "total_overtime": overtime,

#         "monthly_trend": 5,
#         "compliance_rate": compliance
#     }


# # ─────────────────────────────
# # 📦 COMMON RESPONSES
# # ─────────────────────────────

# def success_response(message: str, data: dict = None):
#     return {
#         "success": True,
#         "message": message,
#         "data": data or {}
#     }


# def error_response(message: str):
#     return {
#         "success": False,
#         "message": message
#     }

#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\dailyattendance\utils.py
from jose import jwt, JWTError
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
import os
import uuid
from envconfig.settings import get_settings

settings = get_settings()

# 🔐 JWT CONFIG
SECRET_KEY = "supersecretkey"
ALGORITHM = "HS256"

# 🗄️ MONGO
MONGO_URI = settings.MONGO_URI
client = AsyncIOMotorClient(MONGO_URI)


# ─────────────────────────────
# 🔐 AUTH HELPERS
# ─────────────────────────────

def get_email_from_token(authorization: str) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = authorization.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        email = payload.get("sub")

        if not email:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        return email

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ─────────────────────────────
# 🌐 TENANT HELPERS
# ─────────────────────────────

def extract_domain(email: str) -> str:
    return email.split("@")[1]


def get_tenant_db_name(domain: str) -> str:
    
    return f"tenant__{domain.replace('.', '_')}"


def get_tenant_db(domain: str):
    return client[get_tenant_db_name(domain)]


def get_collection(domain: str, name: str):
    return get_tenant_db(domain)[name]


def get_user_context(authorization: str):
    email = get_email_from_token(authorization)
    domain = extract_domain(email)
    db = get_tenant_db(domain)

    return {
        "email": email,
        "domain": domain,
        "db": db
    }


# ─────────────────────────────
# 📅 DATE HELPERS
# ─────────────────────────────

def get_today_date():
    return datetime.now()


def get_today_only():
    """Only date part (for matching)"""
    return datetime.now().date()


def get_month_range(year: int, month: int):
    start = datetime(year, month, 1)

    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)

    return start, end


def get_day_name(date: datetime):
    return date.strftime("%A")


# ─────────────────────────────
# ⏱️ ATTENDANCE CALCULATION
# ─────────────────────────────

def calculate_total_hours(check_in: datetime, check_out: datetime) -> float:
    if not check_in or not check_out:
        return 0

    diff = check_out - check_in
    hours = diff.total_seconds() / 3600

    return round(hours, 2)


def calculate_overtime(total_hours: float, standard_hours: float = 8) -> float:
    if total_hours > standard_hours:
        return round(total_hours - standard_hours, 2)
    return 0


# ─────────────────────────────
# 🧾 RECORD BUILDER
# ─────────────────────────────

def build_attendance_record(email: str, data: dict):
    now = get_today_date()

    return {
        "id": str(uuid.uuid4()),
        "email": email,
        "date": now,
        "day": get_day_name(now),

        "check_in": now if data["type"] == "in" else None,
        "check_out": None,

        "total_hours": 0,
        "regular_hours": 0,
        "overtime_hours": 0,

        "status": "present",
        "shift_name": "General",
        "location": data.get("location", "Office"),

        "late_by_minutes": 0,
        "early_by_minutes": 0,
        "break_duration": 0,

        "approved_by": None,
        "notes": None
    }


def update_checkout(existing_record: dict):
    now = get_today_date()

    total_hours = calculate_total_hours(existing_record["check_in"], now)
    overtime = calculate_overtime(total_hours)

    return {
        "check_out": now,
        "total_hours": total_hours,
        "overtime_hours": overtime,
        "regular_hours": min(total_hours, 8)
    }


# ─────────────────────────────
# 📊 STATS CALCULATOR
# ─────────────────────────────

def calculate_stats(records: list):
    total_days = len(records)

    present = len([r for r in records if r["status"] == "present"])
    absent = len([r for r in records if r["status"] == "absent"])
    late = len([r for r in records if r["status"] == "late"])
    leave = len([r for r in records if r["status"] == "leave"])

    total_hours = sum([r.get("total_hours", 0) for r in records])
    overtime = sum([r.get("overtime_hours", 0) for r in records])

    avg_hours = round(total_hours / total_days, 2) if total_days > 0 else 0

    compliance = int((present / total_days) * 100) if total_days > 0 else 0

    return {
        "total_working_days": total_days,
        "present_days": present,
        "absent_days": absent,
        "late_days": late,
        "leave_days": leave,
        "wfh_days": 0,

        "total_hours": total_hours,
        "average_hours": avg_hours,
        "total_overtime": overtime,

        "monthly_trend": 5,
        "compliance_rate": compliance
    }


# ─────────────────────────────
# 📦 COMMON RESPONSES
# ─────────────────────────────

def success_response(message: str, data: dict = None):
    return {
        "success": True,
        "message": message,
        "data": data or {}
    }


def error_response(message: str):
    return {
        "success": False,
        "message": message
    }