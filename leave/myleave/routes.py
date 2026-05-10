import os
from fastapi import APIRouter, Depends, HTTPException, Request
from .models import ApplyLeaveRequest
from .utils import build_leave_record
from motor.motor_asyncio import AsyncIOMotorClient
from .utils import auth
from envconfig.settings import get_settings

settings = get_settings()
router = APIRouter()
MONGO_URI = settings.MONGO_URI
_mongo_client = AsyncIOMotorClient(MONGO_URI)

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db


# ✅ 📊 ALL LEAVE DATA (BALANCE + HISTORY + CARRY FORWARD)
@router.get("/leave/dashboard")
async def get_leave_dashboard(
    email: str,
    db=Depends(get_tenant_db)
):
    leave_balance = await db["leave_balance"].find(
        {"email": email}, {"_id": 0}
    ).to_list(100)

    leave_history = await db["leave"].find(
        {"email": email}, {"_id": 0}
    ).to_list(100)

    carry_forward = await db["leave_carry_forward"].find(
        {"email": email}, {"_id": 0}
    ).to_list(100)

    return {
        "leave_balance": leave_balance,
        "leave_history": leave_history,
        "carry_forward": carry_forward
    }


@router.get("/my-leave/history")
async def get_leave_history(
    request: Request,
    db=Depends(get_tenant_db)
):
    try:
        payload, user = await auth(request)
        email = user["email"]

        collection = db["leave_requests"]

        # 📥 fetch records
        cursor = collection.find({"email": email}).sort("applied_date", -1)

        result = []

        async for doc in cursor:
            result.append({
                "id": doc.get("id"),
                "leave_type": doc.get("leave_type"),
                "start_date": doc.get("start_date"),
                "end_date": doc.get("end_date"),
                "days": doc.get("days"),
                "status": doc.get("status"),
                "applied_date": doc.get("applied_date"),
                "reason": doc.get("reason")
            })

        return {
            "success": True,
            "data": result
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e)
        }

# ✅ 📝 APPLY LEAVE
@router.post("/my-leave/apply")
async def apply_leave(
    data: ApplyLeaveRequest,
    db=Depends(get_tenant_db)
):
    collection = db["leave_requests"]

    record = build_leave_record(data.email, data.dict())

    result = await collection.insert_one(record)

    return {
        "id": str(result.inserted_id),
        "success": True,
        "message": "Leave applied successfully"
    }


# ✅ ❌ CANCEL LEAVE
@router.post("/leave/cancel/{leave_id}")
async def cancel_leave(
    leave_id: str,
    email: str,
    db=Depends(get_tenant_db)
):
    collection = db["leave"]

    result = await collection.update_one(
        {"id": leave_id, "email": email},
        {"$set": {"status": "rejected"}}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Leave not found")

    return {
        "success": True,
        "message": "Leave cancelled successfully"
    }