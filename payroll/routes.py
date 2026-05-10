import os
from fastapi import APIRouter, Depends, HTTPException
from .models import ReimbursementModel
from motor.motor_asyncio import AsyncIOMotorClient
from fastapi import Request
from datetime import datetime
from envconfig.settings import get_settings

settings = get_settings()
router = APIRouter()

MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

@router.post("/reimbursement/create")
async def create_reimbursement(
    payload: ReimbursementModel,
    db = Depends(get_tenant_db)
):
    try:
        data = payload.dict()
        data["status"] = "pending"

        # Convert date string → datetime (optional but better)
        data["date"] = datetime.strptime(data["date"], "%Y-%m-%d")

        # Add created_at
        data["created_at"] = datetime.utcnow()

        result = await db["reimbursement"].insert_one(data)

        return {
            "message": "Reimbursement created successfully",
            "id": str(result.inserted_id)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
def serialize_doc(doc):
    doc["_id"] = str(doc["_id"])
    return doc

@router.get("/reimbursement/list")
async def get_reimbursements(
    db = Depends(get_tenant_db)
):
    try:
        data = []
        cursor = db["reimbursement"].find().sort("created_at", -1)

        async for doc in cursor:
            data.append(serialize_doc(doc))

        return {
            "count": len(data),
            "data": data
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))