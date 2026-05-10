# selfservice/resignation/routes.py

from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
from bson import ObjectId

from auth import get_current_user
from config import get_db

from .models import (
    ResignationCreate,
    ResignationUpdate,
    ResignationResponse,
    ResignationWithdrawRequest
)

from .utils import resignation_to_dict

router = APIRouter(prefix="/resignations", tags=["Resignations"])


# Submit resignation
@router.post("/")
async def submit_resignation(
    data: ResignationCreate,
    current_user=Depends(get_current_user),
    db=Depends(get_db)
):

    doc = {
        "employeeId": current_user.employeeId,
        "employeeName": current_user.name,
        "reason": data.reason,
        "lastWorkingDay": data.lastWorkingDay,
        "noticePeriod": data.noticePeriod,
        "additionalDetails": data.additionalDetails,
        "status": "Pending",
        "requestedDate": datetime.utcnow().isoformat(),
        "submittedDate": datetime.utcnow().isoformat(),
        "createdAt": datetime.utcnow(),
        "updatedAt": datetime.utcnow()
    }

    result = await db.resignations.insert_one(doc)

    doc["id"] = str(result.inserted_id)

    return doc


# Get my resignations
@router.get("/")
async def list_resignations(
    current_user=Depends(get_current_user),
    db=Depends(get_db)
):

    cursor = db.resignations.find(
        {"employeeId": current_user.employeeId}
    ).sort("requestedDate", -1)

    results = []

    async for doc in cursor:
        results.append(resignation_to_dict(doc))

    return {"requests": results}


# Withdraw resignation
@router.post("/withdraw")
async def withdraw_resignation(
    payload: ResignationWithdrawRequest,
    current_user=Depends(get_current_user),
    db=Depends(get_db)
):

    ids = [ObjectId(i) for i in payload.requestIds]

    result = await db.resignations.update_many(
        {
            "_id": {"$in": ids},
            "employeeId": current_user.employeeId,
            "status": {"$in": ["Pending", "Under Review"]}
        },
        {
            "$set": {
                "status": "Withdrawn",
                "updatedAt": datetime.utcnow()
            }
        }
    )

    return {"withdrawn": result.modified_count}