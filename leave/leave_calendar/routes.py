import os
from fastapi import APIRouter, Depends, HTTPException
from typing import List
from bson import ObjectId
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

def serialize_doc(doc):
    doc["_id"] = str(doc["_id"])
    return doc

# @router.get("/leave-requests")
# async def get_leave_requests(db = Depends(get_tenant_db)):
#     try:
#         collection = db["leave_requests"]

#         now = datetime.utcnow().isoformat()
        
#         data = await collection.find({
#             "start_date": { "$gt": now }
#         }).to_list(length=None)
        
#         return {
#             "status": "success",
#             "count": len(data),
#             "data": [serialize_doc(doc) for doc in data]
#         }

#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

@router.get("/leave-requests")
async def get_leave_requests(db = Depends(get_tenant_db)):
    try:
        collection = db["leave_requests"]

        data = await collection.find().to_list(length=None)
        
        return {
            "status": "success",
            "count": len(data),
            "data": [serialize_doc(doc) for doc in data]
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/leave-requests/{request_id}/approve")
async def update_leave_request(request_id: str, db = Depends(get_tenant_db)):
    try:
        collection = db["leave_requests"]
        result = await collection.update_one(
            {"id": request_id},
            {"$set": {"status": "approved"}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Leave request not found")
        
        return {
            "status": "success",
            "message": "Leave request updated successfully",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.put("/leave-requests/{request_id}/reject")
async def update_leave_request(request_id: str, db = Depends(get_tenant_db)):
    try:
        collection = db["leave_requests"]
        result = await collection.update_one(
            {"id": request_id},
            {"$set": {"status": "rejected"}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Leave request not found")
        
        return {
            "status": "success",
            "message": "Leave request updated successfully",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))