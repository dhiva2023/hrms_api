from http.client import HTTPException
from datetime import timezone
from bson import ObjectId
from jose import JWTError
from jose import JWTError
import jwt
from motor.motor_asyncio import AsyncIOMotorClient
from fastapi import APIRouter, Depends, Header, Query
from datetime import datetime
from fastapi import Request
from .models import LeaveEntry
from envconfig.settings import get_settings
import datetime as dt

settings = get_settings()
SECRET_KEY = settings.JWT_SECRET
ALGORITHM = settings.JWT_ALGORITHM
MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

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

def get_email_from_token(authorization: str) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = authorization.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        domain_id = payload.get("domain_id")

        if not email:
            raise HTTPException(status_code=401, detail="Invalid token")

        return {"email": email, "domain_id": domain_id}

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    
async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

async def check_collection_exists(db_name: str, collection_name: str):
    db = _mongo_client[db_name]
    collections = await db.list_collection_names()
    return collection_name in collections


@router.post("/create-leave")
async def create_leave(
    data: LeaveEntry,
    db = Depends(get_tenant_db),
    authorization: str = Header(None),
):
    try:
        current_user = get_email_from_token(authorization)
        await db["leave_entry"].create_index("employee_id")
        await db["leave_entry"].create_index("employee_name")
        # ✅ Convert string → UTC datetime (start of day)
        from_date = dt.datetime.strptime(data.from_date, "%Y-%m-%d").replace(
            tzinfo=dt.timezone.utc
        )

        to_date = dt.datetime.strptime(data.to_date, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, microsecond=999999,
            tzinfo=dt.timezone.utc
        )

        leave_doc = {
            "employee_id": data.employee_id,
            "employee_name": data.employee_name,
            "email": data.employee_email,
            "leave_type": data.leave_type,
            "from_date": from_date,
            "to_date": to_date,
            "reason": data.reason,
            "created_at": datetime.now(timezone.utc),
            "is_active": True
        }

        result = await db["leave_entry"].insert_one(leave_doc)

        return {
            "success": True,
            "message": "Leave created successfully",
            "id": str(result.inserted_id)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@router.get("/get-leaves")
async def get_leaves(
    db = Depends(get_tenant_db),
    authorization: str = Header(None),
):
    try:
        current_user = get_email_from_token(authorization)

        today = datetime.utcnow()

        query = {
            "email": current_user['email'],
            "to_date": {"$gte": today}
        }

        cursor = db["leave_entry"].find(query).sort("from_date", 1)

        leaves = await cursor.to_list(length=100)

        return {
            "success": True,
            "data": serialize_mongo(leaves)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }