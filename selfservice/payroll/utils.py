# selfservice/payroll/utils.py
import os
from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional, Dict, Any
from datetime import datetime
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from envconfig.settings import get_settings

# ================= DATABASE =================

settings = get_settings()

MONGODB_URL = settings.MONGO_URI
DATABASE_NAME =  "hrms"
MONGODB_URL = settings.MONGO_URI

client = None
db = None

async def get_database():
    global client, db
    if client is None:
        client = AsyncIOMotorClient(MONGODB_URL)
        db = client[DATABASE_NAME]
    return db

async def get_payslips_collection():
    database = await get_database()
    return database["payslips"]

async def get_payroll_queries_collection():
    database = await get_database()
    return database["payroll_queries"]

# ================= JWT SECURITY =================

security = HTTPBearer()
SECRET_KEY = settings.JWT_SECRET

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])

        if not payload.get("email") or not payload.get("domain_id"):
            raise HTTPException(status_code=401, detail="Invalid token payload")

        return payload

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ================= BUSINESS LOGIC =================

def generate_payslip_number(employee_id: str, year: int, month: int, sequence: int = 1) -> str:
    seq = f"{sequence:03d}"
    return f"{employee_id}-{year}{month:02d}-{seq}"

def get_financial_year(dt: Optional[datetime] = None) -> str:
    if dt is None:
        dt = datetime.utcnow()

    year = dt.year
    month = dt.month

    if month >= 4:
        return f"{year}-{str(year + 1)[-2:]}"
    else:
        return f"{year - 1}-{str(year)[-2:]}"

async def calculate_payroll_summary(
    domain_id: str,
    email: str,
    year: Optional[int] = None
) -> Dict[str, Any]:

    collection = await get_payslips_collection()

    query = {
        "domain_id": domain_id,
        "email": email
    }

    if year:
        query["year"] = year

    pipeline = [
        {"$match": query},
        {
            "$group": {
                "_id": None,
                "totalGross": {"$sum": "$grossSalary"},
                "totalDeductions": {"$sum": "$deductions"},
                "totalNet": {"$sum": "$netSalary"},
                "count": {"$sum": 1},
                "latestPaymentDate": {"$max": "$paymentDate"},
                "pendingCount": {
                    "$sum": {
                        "$cond": [{"$eq": ["$status", "pending"]}, 1, 0]
                    }
                }
            }
        }
    ]

    result = await collection.aggregate(pipeline).to_list(1)

    if not result:
        return {
            "totalGross": 0,
            "totalNet": 0,
            "totalDeductions": 0,
            "averageMonthlySalary": 0,
            "pendingPayslips": 0,
            "lastUpdated": None
        }

    data = result[0]

    return {
        "totalGross": data["totalGross"],
        "totalNet": data["totalNet"],
        "totalDeductions": data["totalDeductions"],
        "averageMonthlySalary": data["totalNet"] / data["count"] if data["count"] else 0,
        "pendingPayslips": data["pendingCount"],
        "lastUpdated": data["latestPaymentDate"]
    }