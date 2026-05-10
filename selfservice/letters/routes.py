# selfservice/letters/routes.py

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Body
from fastapi.responses import StreamingResponse
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import csv
import io
import uuid
import logging
from bson import ObjectId

from .models import (
    LetterCreate, LetterResponse, LetterUpdate, LetterRequest,
    LetterStats, LetterListResponse, LetterBulkAction,
    LetterType, LetterStatus, LetterPriority
)
from .utils import get_letters_collection, letter_to_dict, calculate_due_date
from utils import get_current_user
from config import get_database

router = APIRouter(prefix="/selfservice/letters", tags=["Letters"])
logger = logging.getLogger(__name__)


def generate_letter_id() -> str:
    return f"LTR-{datetime.utcnow().strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"


def get_default_approver(letter_type: str) -> str:
    approvers = {
        "Employment Verification": "HR Manager",
        "Salary Certificate": "Finance Manager",
        "Experience Certificate": "HR Department",
        "No Objection Certificate (NOC)": "Department Head",
        "Relieving Letter": "HR Manager",
        "Bonafide Certificate": "HR Department",
        "Address Proof Letter": "HR Manager",
        "Promotion Letter": "Department Head"
    }
    return approvers.get(letter_type, "HR Manager")


def get_estimated_time(letter_type: str) -> str:
    estimates = {
        "Employment Verification": "2-3 business days",
        "Salary Certificate": "3-5 business days",
        "Experience Certificate": "2-4 business days",
        "No Objection Certificate (NOC)": "3-5 business days",
        "Relieving Letter": "5-7 business days",
        "Bonafide Certificate": "2-3 business days",
        "Address Proof Letter": "1-2 business days",
        "Promotion Letter": "3-5 business days"
    }
    return estimates.get(letter_type, "3-5 business days")


@router.get("/", response_model=LetterListResponse)
async def get_letters(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    sortBy: str = Query("requestedDate"),
    sortOrder: str = Query("desc"),
    status: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"📋 Fetching letters for user: {current_user.get('email')}")

    try:
        collection = get_letters_collection(request)

        query = {
            "$or": [
                {"employeeId": current_user.get("employeeId")},
                {"requestedBy": current_user.get("email")}
            ]
        }

        if status and status != "All":
            query["status"] = status
        if type and type != "All":
            query["type"] = type
        if priority and priority != "All":
            query["priority"] = priority
        if search:
            query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"description": {"$regex": search, "$options": "i"}},
                {"type": {"$regex": search, "$options": "i"}},
                {"approver": {"$regex": search, "$options": "i"}}
            ]

        total_count = await collection.count_documents(query)
        total_pages = (total_count + limit - 1) // limit if total_count > 0 else 1

        sort_field = sortBy if sortBy in ["requestedDate", "name", "status", "dueDate"] else "requestedDate"
        sort_dir = 1 if sortOrder == "asc" else -1

        skip = (page - 1) * limit
        cursor = collection.find(query).sort(sort_field, sort_dir).skip(skip).limit(limit)

        letters = []
        async for doc in cursor:
            if doc.get("dueDate") and doc.get("status") == "Pending":
                due_date = doc["dueDate"]
                if isinstance(due_date, datetime) and due_date < datetime.utcnow():
                    doc["isOverdue"] = True
            letters.append(letter_to_dict(doc))

        logger.info(f"✅ Found {len(letters)} letters")

        return LetterListResponse(
            letters=letters,
            page=page,
            limit=limit,
            totalCount=total_count,
            totalPages=total_pages
        )

    except Exception as e:
        logger.error(f"❌ Error fetching letters: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch letters: {str(e)}")


@router.post("/request", response_model=LetterResponse, status_code=201)
async def request_letter(
    request: Request,
    letter_data: LetterRequest,
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"📝 Requesting new letter for user: {current_user.get('email')}")

    try:
        collection = get_letters_collection(request)

        letter_id = generate_letter_id()
        now = datetime.utcnow()

        employee_name = current_user.get("name", "Unknown")
        employee_id = current_user.get("employeeId", "EMP-001")
        department = current_user.get("department", "General")
        email = current_user.get("email", "")

        due_days = {"high": 2, "medium": 5, "low": 7}
        days_to_add = due_days.get(letter_data.priority or "medium", 5)
        due_date = now + timedelta(days=days_to_add)

        letter_doc = {
            "letterId": letter_id,
            "name": letter_data.letterType,
            "type": letter_data.letterType,
            "status": "Pending",
            "priority": letter_data.priority or "medium",
            "urgency": letter_data.urgency or "normal",
            "purpose": letter_data.purpose,
            "addressedTo": letter_data.addressedTo or "To Whom It May Concern",
            "additionalInfo": letter_data.additionalInfo,
            "employeeName": employee_name,
            "employeeId": employee_id,
            "department": department,
            "email": email,
            "requestedBy": email,
            "requestedDate": now,
            "dueDate": due_date,
            "approver": get_default_approver(letter_data.letterType),
            "estimatedTime": get_estimated_time(letter_data.letterType),
            "description": f"Request for {letter_data.letterType} - {letter_data.purpose[:50]}...",
            "actionedOn": "-",
            "isOverdue": False,
            "createdAt": now,
            "updatedAt": now
        }

        result = await collection.insert_one(letter_doc)
        letter_doc["_id"] = result.inserted_id

        logger.info(f"✅ Letter requested: {letter_id}")

        return letter_to_dict(letter_doc)

    except Exception as e:
        logger.error(f"❌ Error requesting letter: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to request letter: {str(e)}")


@router.get("/{letter_id}", response_model=LetterResponse)
async def get_letter(
    letter_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"🔍 Fetching letter: {letter_id}")

    try:
        collection = get_letters_collection(request)

        query = {
            "$or": [
                {"employeeId": current_user.get("employeeId")},
                {"requestedBy": current_user.get("email")}
            ]
        }

        if letter_id.startswith("LTR-"):
            query["letterId"] = letter_id
        elif ObjectId.is_valid(letter_id):
            query["_id"] = ObjectId(letter_id)
        else:
            raise HTTPException(status_code=400, detail="Invalid letter ID format")

        letter = await collection.find_one(query)

        if not letter:
            raise HTTPException(status_code=404, detail="Letter not found")

        return letter_to_dict(letter)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error fetching letter: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch letter: {str(e)}")


@router.patch("/{letter_id}", response_model=LetterResponse)
async def update_letter(
    letter_id: str,
    request: Request,
    update_data: LetterUpdate,
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"✏️ Updating letter: {letter_id}")

    try:
        collection = get_letters_collection(request)

        query = {
            "$or": [
                {"employeeId": current_user.get("employeeId")},
                {"requestedBy": current_user.get("email")}
            ]
        }

        if letter_id.startswith("LTR-"):
            query["letterId"] = letter_id
        elif ObjectId.is_valid(letter_id):
            query["_id"] = ObjectId(letter_id)
        else:
            raise HTTPException(status_code=400, detail="Invalid letter ID format")

        existing = await collection.find_one(query)

        if not existing:
            raise HTTPException(status_code=404, detail="Letter not found")

        if existing.get("status") != "Pending":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot update letter with status: {existing.get('status')}"
            )

        update_dict = update_data.dict(exclude_unset=True)

        if not update_dict:
            raise HTTPException(status_code=400, detail="No fields to update")

        update_dict["updatedAt"] = datetime.utcnow()

        await collection.update_one({"_id": existing["_id"]}, {"$set": update_dict})
        updated = await collection.find_one({"_id": existing["_id"]})

        logger.info(f"✅ Letter updated: {letter_id}")

        return letter_to_dict(updated)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error updating letter: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update letter: {str(e)}")


@router.delete("/{letter_id}")
async def delete_letter(
    letter_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"🗑️ Deleting letter: {letter_id}")

    try:
        collection = get_letters_collection(request)

        query = {
            "$or": [
                {"employeeId": current_user.get("employeeId")},
                {"requestedBy": current_user.get("email")}
            ]
        }

        if letter_id.startswith("LTR-"):
            query["letterId"] = letter_id
        elif ObjectId.is_valid(letter_id):
            query["_id"] = ObjectId(letter_id)
        else:
            raise HTTPException(status_code=400, detail="Invalid letter ID format")

        existing = await collection.find_one(query)

        if not existing:
            raise HTTPException(status_code=404, detail="Letter not found")

        if existing.get("status") != "Pending":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot delete letter with status: {existing.get('status')}"
            )

        result = await collection.delete_one({"_id": existing["_id"]})

        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Letter not found")

        logger.info(f"✅ Letter deleted: {letter_id}")

        return {"message": "Letter deleted successfully", "letterId": letter_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error deleting letter: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete letter: {str(e)}")


@router.post("/bulk/cancel")
async def bulk_cancel_letters(
    request: Request,
    payload: LetterBulkAction,
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"📦 Bulk cancelling {len(payload.letterIds)} letters")

    try:
        collection = get_letters_collection(request)

        object_ids = []
        letter_ids = []

        for lid in payload.letterIds:
            if lid.startswith("LTR-"):
                letter_ids.append(lid)
            elif ObjectId.is_valid(lid):
                object_ids.append(ObjectId(lid))

        id_query = []
        if object_ids:
            id_query.append({"_id": {"$in": object_ids}})
        if letter_ids:
            id_query.append({"letterId": {"$in": letter_ids}})

        if not id_query:
            raise HTTPException(status_code=400, detail="No valid letter IDs provided")

        result = await collection.update_many(
            {
                "$and": [
                    {"$or": id_query},
                    {
                        "$or": [
                            {"employeeId": current_user.get("employeeId")},
                            {"requestedBy": current_user.get("email")}
                        ]
                    },
                    {"status": "Pending"}
                ]
            },
            {
                "$set": {
                    "status": "Cancelled",
                    "updatedAt": datetime.utcnow(),
                    "cancelledAt": datetime.utcnow(),
                    "cancelledBy": current_user.get("email")
                }
            }
        )

        logger.info(f"✅ Cancelled {result.modified_count} letters")

        if result.modified_count == 0:
            return {"message": "No eligible letters found to cancel", "cancelledCount": 0}

        return {
            "message": f"Successfully cancelled {result.modified_count} letter(s)",
            "cancelledCount": result.modified_count
        }

    except Exception as e:
        logger.error(f"❌ Error cancelling letters: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel letters: {str(e)}")


@router.get("/export/csv")
async def export_letters_csv(
    request: Request,
    status: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sortBy: str = Query("requestedDate"),
    sortOrder: str = Query("desc"),
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"📊 Exporting letters CSV for: {current_user.get('email')}")

    try:
        collection = get_letters_collection(request)

        query = {
            "$or": [
                {"employeeId": current_user.get("employeeId")},
                {"requestedBy": current_user.get("email")}
            ]
        }

        if status and status != "All":
            query["status"] = status
        if type and type != "All":
            query["type"] = type
        if priority and priority != "All":
            query["priority"] = priority
        if search:
            query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"type": {"$regex": search, "$options": "i"}},
                {"purpose": {"$regex": search, "$options": "i"}}
            ]

        sort_dir = 1 if sortOrder == "asc" else -1
        cursor = collection.find(query).sort(sortBy, sort_dir)

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Letter ID", "Name", "Type", "Status", "Priority",
            "Purpose", "Addressed To", "Requested Date", "Due Date",
            "Approver", "Actioned On", "Department", "Employee Name",
            "Employee ID", "Additional Info", "Is Overdue"
        ])

        async for doc in cursor:
            writer.writerow([
                doc.get("letterId", ""),
                doc.get("name", ""),
                doc.get("type", ""),
                doc.get("status", ""),
                doc.get("priority", ""),
                doc.get("purpose", ""),
                doc.get("addressedTo", ""),
                doc.get("requestedDate").strftime("%Y-%m-%d") if isinstance(doc.get("requestedDate"), datetime) else "",
                doc.get("dueDate").strftime("%Y-%m-%d") if isinstance(doc.get("dueDate"), datetime) else "",
                doc.get("approver", ""),
                doc.get("actionedOn", "-"),
                doc.get("department", ""),
                doc.get("employeeName", ""),
                doc.get("employeeId", ""),
                doc.get("additionalInfo", ""),
                "Yes" if doc.get("isOverdue") else "No"
            ])

        output.seek(0)
        filename = f"letters-export-{datetime.now().strftime('%Y%m%d-%H%M%S')}.csv"

        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    except Exception as e:
        logger.error(f"❌ Error exporting: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to export letters: {str(e)}")


@router.get("/stats/summary", response_model=LetterStats)
async def get_letter_stats(
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    logger.info(f"📊 Fetching stats for: {current_user.get('email')}")

    try:
        collection = get_letters_collection(request)

        query = {
            "$or": [
                {"employeeId": current_user.get("employeeId")},
                {"requestedBy": current_user.get("email")}
            ]
        }

        pipeline = [
            {"$match": query},
            {"$group": {"_id": "$status", "count": {"$sum": 1}}}
        ]

        cursor = collection.aggregate(pipeline)
        status_counts = {"Pending": 0, "Approved": 0, "Rejected": 0, "Generated": 0}

        async for doc in cursor:
            if doc["_id"] in status_counts:
                status_counts[doc["_id"]] = doc["count"]

        urgent_count = await collection.count_documents({
            **query,
            "priority": "high",
            "status": "Pending"
        })

        today = datetime.utcnow()
        overdue_count = await collection.count_documents({
            **query,
            "dueDate": {"$lt": today},
            "status": "Pending"
        })

        await collection.update_many(
            {**query, "dueDate": {"$lt": today}, "status": "Pending"},
            {"$set": {"isOverdue": True}}
        )

        return LetterStats(
            total=sum(status_counts.values()),
            pending=status_counts["Pending"],
            approved=status_counts["Approved"],
            rejected=status_counts["Rejected"],
            generated=status_counts["Generated"],
            urgent=urgent_count,
            overdue=overdue_count
        )

    except Exception as e:
        logger.error(f"❌ Error calculating stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to calculate stats: {str(e)}")


@router.get("/types/list")
async def get_letter_types():
    return {"types": [
        {"id": "employment", "name": "Employment Verification", "icon": "Briefcase"},
        {"id": "salary", "name": "Salary Certificate", "icon": "DollarSign"},
        {"id": "experience", "name": "Experience Certificate", "icon": "Award"},
        {"id": "noc", "name": "No Objection Certificate (NOC)", "icon": "FileCheck"},
        {"id": "relieving", "name": "Relieving Letter", "icon": "LogOut"},
        {"id": "bonafide", "name": "Bonafide Certificate", "icon": "Shield"},
        {"id": "address", "name": "Address Proof Letter", "icon": "Building"},
        {"id": "promotion", "name": "Promotion Letter", "icon": "TrendingUpIcon"}
    ]}


@router.get("/status/list")
async def get_status_list():
    return {"statuses": ["Pending", "Approved", "Rejected", "Generated", "Cancelled"]}


@router.get("/priorities/list")
async def get_priority_list():
    return {"priorities": ["low", "medium", "high"]}


@router.patch("/admin/{letter_id}/review")
async def review_letter(
    letter_id: str,
    request: Request,
    review_data: dict = Body(...),
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") not in ["admin", "hr_manager", "finance_manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    logger.info(f"🔍 Admin reviewing letter: {letter_id}")

    try:
        collection = get_letters_collection(request)

        query = {}
        if letter_id.startswith("LTR-"):
            query["letterId"] = letter_id
        elif ObjectId.is_valid(letter_id):
            query["_id"] = ObjectId(letter_id)
        else:
            raise HTTPException(status_code=400, detail="Invalid letter ID format")

        existing = await collection.find_one(query)

        if not existing:
            raise HTTPException(status_code=404, detail="Letter not found")

        status = review_data.get("status")
        comments = review_data.get("comments")

        if status not in ["Approved", "Rejected"]:
            raise HTTPException(status_code=400, detail="Invalid status")

        now = datetime.utcnow()
        update_data = {
            "status": status,
            "actionedOn": now.strftime("%Y-%m-%d"),
            "reviewedBy": current_user.get("email"),
            "reviewedAt": now,
            "updatedAt": now
        }

        if comments:
            update_data["reviewComments"] = comments

        await collection.update_one({"_id": existing["_id"]}, {"$set": update_data})

        logger.info(f"✅ Letter {letter_id} → {status}")

        return {"message": f"Letter {status.lower()} successfully", "letterId": letter_id, "status": status}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error reviewing letter: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to review letter: {str(e)}")


@router.post("/admin/{letter_id}/generate")
async def generate_letter_document(
    letter_id: str,
    request: Request,
    document_data: dict = Body(...),
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") not in ["admin", "hr_manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    logger.info(f"📄 Generating document for letter: {letter_id}")

    try:
        collection = get_letters_collection(request)

        query = {}
        if letter_id.startswith("LTR-"):
            query["letterId"] = letter_id
        elif ObjectId.is_valid(letter_id):
            query["_id"] = ObjectId(letter_id)
        else:
            raise HTTPException(status_code=400, detail="Invalid letter ID format")

        existing = await collection.find_one(query)

        if not existing:
            raise HTTPException(status_code=404, detail="Letter not found")

        if existing.get("status") != "Approved":
            raise HTTPException(
                status_code=400,
                detail=f"Letter must be approved first. Current status: {existing.get('status')}"
            )

        download_url = f"/api/selfservice/letters/download/{letter_id}.pdf"
        now = datetime.utcnow()

        await collection.update_one(
            {"_id": existing["_id"]},
            {"$set": {
                "status": "Generated",
                "downloadUrl": download_url,
                "fileSize": "245 KB",
                "fileType": "application/pdf",
                "generatedAt": now,
                "updatedAt": now
            }}
        )

        logger.info(f"✅ Document generated: {letter_id}")

        return {"message": "Document generated successfully", "letterId": letter_id, "downloadUrl": download_url, "status": "Generated"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error generating document: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to generate document: {str(e)}")


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "letters-api", "timestamp": datetime.utcnow().isoformat()}


@router.get("/test")
async def test_endpoint():
    return {"status": "working", "endpoint": "letters-router", "timestamp": datetime.utcnow().isoformat()}