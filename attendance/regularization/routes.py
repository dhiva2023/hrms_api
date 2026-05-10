# selfservice/attendance/regularizations/routes.py

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from datetime import datetime
from bson import ObjectId
import csv
import io

from motor.motor_asyncio import AsyncIOMotorClient

router = APIRouter(prefix="/attendance/regularizations", tags=["Regularizations"])

# =========================
# DB CONNECTION
# =========================
def get_db():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    return client["hrms"]


# =========================
# DUMMY AUTH (replace later)
# =========================
async def get_current_user():
    return {
        "employeeId": "EMP001",
        "name": "Demo User"
    }


# ======================================================
# GET ALL REQUESTS
# ======================================================
@router.get("")
async def get_requests(
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    cursor = db.regularizations.find({"employeeId": user["employeeId"]}).sort("submitted_on", -1)

    requests = []

    async for doc in cursor:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        requests.append(doc)

    return {
        "data": {
            "requests": requests
        }
    }


# ======================================================
# STATS
# ======================================================
@router.get("/stats")
async def get_stats(
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    records = db.regularizations.find({"employeeId": user["employeeId"]})

    total = pending = approved = rejected = cancelled = 0

    async for r in records:
        total += 1
        if r["status"] == "pending":
            pending += 1
        elif r["status"] == "approved":
            approved += 1
        elif r["status"] == "rejected":
            rejected += 1
        elif r["status"] == "cancelled":
            cancelled += 1

    approval_rate = round((approved / total) * 100, 2) if total else 0

    return {
        "data": {
            "total_requests": total,
            "pending": pending,
            "approved": approved,
            "rejected": rejected,
            "cancelled": cancelled,
            "this_month": total,  # simple version
            "approval_rate": approval_rate
        }
    }


# ======================================================
# SUBMIT
# ======================================================
@router.post("/submit")
async def submit_request(
    payload: dict,
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    now = datetime.utcnow().isoformat()

    doc = {
        "employeeId": user["employeeId"],
        "date": payload.get("date"),
        "type": payload.get("type"),
        "reason": payload.get("reason"),
        "actual_check_in": payload.get("actual_check_in"),
        "actual_check_out": payload.get("actual_check_out"),
        "regular_check_in": payload.get("regular_check_in"),
        "regular_check_out": payload.get("regular_check_out"),

        "status": "pending",
        "submitted_on": now,

        "reviewed_by": None,
        "reviewed_at": None
    }

    result = await db.regularizations.insert_one(doc)

    return {
        "success": True,
        "id": str(result.inserted_id)
    }


# ======================================================
# UPDATE
# ======================================================
@router.put("/update")
async def update_request(
    payload: dict,
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    request_id = payload.get("request_id")

    if not request_id:
        raise HTTPException(status_code=400, detail="request_id required")

    await db.regularizations.update_one(
        {"_id": ObjectId(request_id), "employeeId": user["employeeId"]},
        {
            "$set": {
                "date": payload.get("date"),
                "type": payload.get("type"),
                "reason": payload.get("reason"),
                "actual_check_in": payload.get("actual_check_in"),
                "actual_check_out": payload.get("actual_check_out"),
                "regular_check_in": payload.get("regular_check_in"),
                "regular_check_out": payload.get("regular_check_out"),
            }
        }
    )

    return {"success": True}


# ======================================================
# CANCEL
# ======================================================
@router.delete("/cancel/{request_id}")
async def cancel_request(
    request_id: str,
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    await db.regularizations.update_one(
        {"_id": ObjectId(request_id), "employeeId": user["employeeId"]},
        {"$set": {"status": "cancelled"}}
    )

    return {"success": True}


# ======================================================
# EXPORT CSV
# ======================================================
@router.get("/export")
async def export_requests(
    db=Depends(get_db),
    user=Depends(get_current_user)
):

    cursor = db.regularizations.find({"employeeId": user["employeeId"]})

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Date", "Type", "Reason", "Status", "Submitted On"
    ])

    async for doc in cursor:
        writer.writerow([
            doc.get("date"),
            doc.get("type"),
            doc.get("reason"),
            doc.get("status"),
            doc.get("submitted_on"),
        ])

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=regularizations.csv"}
    )