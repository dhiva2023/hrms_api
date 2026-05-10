import os
from fastapi import APIRouter, Depends, Request
from fastapi.params import Header

from globalmodels import APIResponse
from .model import ShiftScheduleCreate
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import date, datetime
from envconfig.settings import get_settings
from fastapi import APIRouter, HTTPException
from jose import jwt, JWTError
from bson import ObjectId

settings = get_settings()
SECRET_KEY = settings.JWT_SECRET
ALGORITHM = settings.JWT_ALGORITHM
JWT_SECRET = settings.JWT_SECRET
MONGO_URI = settings.MONGO_URI
router = APIRouter()
client = AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
_mongo_client = AsyncIOMotorClient(MONGO_URI)

def get_tenant_db(request: Request):
    tenant_db_name = request.state.tenant
    return client[tenant_db_name]

def decode_token(token: str):
    return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])

async def get_tenant_db_from_request(auth_header: str):
    if not auth_header or not auth_header.startswith("Bearer "):
        raise ValueError("Missing or malformed Authorization header")
    
    token = auth_header.split(" ")[1]
    master_db = _mongo_client["test_db"]
    payload = decode_token(token)
    email = payload.get("sub")

    domain_id = payload.get("domain_id")
    if not domain_id:
        raise ValueError("domain_id missing")
    # users = await master_db["test_users"].find_one({"user_email": email})
    # if not users:
    #     raise ValueError("user not found")

    return domain_id, email

async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = authorization.split(" ")[1]  # Bearer <token>
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        email = payload.get("sub")  # usually stored in 'sub'
        domain_id = payload.get("domain_id")
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        return {"email": email, "domain_id": domain_id}

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

def serialize_doc(doc: dict) -> dict:
    """Convert MongoDB doc to JSON-serializable dict."""
    return {
        "id": str(doc["_id"]) if "_id" in doc else None,
        "priority": doc.get("priority"),
        "reason": doc.get("reason"),
        "shiftType": doc.get("shift_type"),
        "isApproved": doc.get("is_approved"),
        "employeeId": doc.get("employee_id"),
        "domainId": doc.get("domain_id"),
        "email": doc.get("email"),
        "fromDate": doc.get("from_date"),
        "toDate": doc.get("to_date"),
    }


async def create_shift_schedule(db, payload):
    data = payload.model_dump()  # use model_dump() for Pydantic v2
    result = await db.shift_schedules.insert_one(data)
    
    # Fetch the inserted doc cleanly instead of spreading mutated data
    inserted = await db.shift_schedules.find_one({"_id": result.inserted_id})
    return serialize_doc(inserted)


async def get_shift_schedules(db, current_user):
    schedules = []
    async for doc in db.shift_schedules.find({"email": current_user["email"]}):
        schedules.append(serialize_doc(doc))
    return schedules

@router.post("/request")
async def create_schedule(
    payload: ShiftScheduleCreate,
    db=Depends(get_tenant_db),
):
    res = await create_shift_schedule(db, payload)

    return APIResponse(
        success=True,
        message="Shift schedule request created successfully",
        data=res
    )

@router.post("/update-request/{schedule_id}")
async def update_schedule(
    schedule_id: str,
    payload: ShiftScheduleCreate,
    db=Depends(get_tenant_db)
):
    result = await db.shift_schedules.update_one(
        {"_id": ObjectId(schedule_id)},
        {"$set": payload.model_dump()}
    )
    if result.matched_count == 0:
        return {"error": "Schedule not found"}
    
    updated_doc = await db.shift_schedules.find_one({"_id": ObjectId(schedule_id)})
    res = serialize_doc(updated_doc)
    return APIResponse(
        success=True,
        message="Shift schedule updated successfully",
        data=res
    )

@router.get("/get-shift-schedules")
async def fetch_schedules(
    db=Depends(get_tenant_db),
    current_user=Depends(get_current_user)
):
    return await get_shift_schedules(db, current_user)