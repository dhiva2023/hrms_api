import os
from fastapi import APIRouter, Depends, Request
from uuid import uuid4
from datetime import datetime
from .models import LeavePolicy
from motor.motor_asyncio import AsyncIOMotorClient
from envconfig.settings import get_settings

settings = get_settings()
router = APIRouter()
MONGO_URI = settings.MONGO_URI
_mongo_client = AsyncIOMotorClient(MONGO_URI)

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

def leave_policy_collection(db):
    return db["leave_policies"]

@router.post("/create-leave-type")
async def create_leave_policy(
    payload: LeavePolicy,
    db = Depends(get_tenant_db)
):
    try:
        collection = db["leave_policies"]

        data = payload.dict()

        data["id"] = str(uuid4())
        data["created_at"] = datetime.utcnow().isoformat()
        data["updated_at"] = datetime.utcnow().isoformat()

        await collection.insert_one(data)

        return {
            "message": "Leave policy created successfully",
            "id": data["id"]
        }

    except Exception as e:
        return {"error": str(e)}
    
@router.get("/leave-policy")
async def get_leave_policies(
    db = Depends(get_tenant_db)
):
    try:
        collection = db["leave_policies"]

        data = await collection.find({}, {"_id": 0}).to_list(100)

        return {
            "data": data,
            "count": len(data)
        }

    except Exception as e:
        return {"error": str(e)}