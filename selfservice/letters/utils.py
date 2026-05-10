# selfservice/letters/utils.py
from datetime import datetime
from typing import Dict, Any
from motor.motor_asyncio import AsyncIOMotorCollection
from bson import ObjectId
from fastapi import Request
from config import motor_client


def get_letters_collection(request: Request) -> AsyncIOMotorCollection:
    tenant_db_name = getattr(request.state, "tenant", "default_db")
    db = motor_client[tenant_db_name]
    return db["letters"]


def letter_to_dict(doc: Dict[str, Any]) -> Dict[str, Any]:
    if not doc:
        return {}

    doc["id"] = str(doc["_id"])
    del doc["_id"]

    for key in ["requestedDate", "actionedOn", "dueDate", "createdAt", "updatedAt"]:
        if key in doc and isinstance(doc[key], datetime):
            doc[key] = doc[key].isoformat()

    doc.setdefault("actionedOn", "-")
    doc.setdefault("downloadUrl", None)
    doc.setdefault("fileSize", None)
    doc.setdefault("fileType", None)
    doc.setdefault("priority", "medium")
    doc.setdefault("description", "")

    if "requestedDate" in doc:
        try:
            req_date = datetime.fromisoformat(doc["requestedDate"])
            today = datetime.utcnow()
            days_passed = (today - req_date).days
            if doc.get("status") == "Pending" and days_passed > 7:
                doc["isOverdue"] = True
            elif doc.get("status") == "Approved" and days_passed > 3:
                doc["isOverdue"] = True
            else:
                doc["isOverdue"] = False
        except:
            doc["isOverdue"] = False

    if "dueDate" in doc:
        try:
            due = datetime.fromisoformat(doc["dueDate"])
            today = datetime.utcnow()
            delta = due - today
            doc["daysRemaining"] = max(0, delta.days) if delta.days >= 0 else 0
        except:
            doc["daysRemaining"] = 0
    else:
        doc["daysRemaining"] = 0

    return doc


def calculate_letter_stats(letters: list[dict]) -> dict:
    total = len(letters)
    pending = sum(1 for l in letters if l.get("status") == "Pending")
    approved = sum(1 for l in letters if l.get("status") == "Approved")
    rejected = sum(1 for l in letters if l.get("status") == "Rejected")
    generated = sum(1 for l in letters if l.get("status") == "Generated")
    urgent = sum(1 for l in letters if l.get("priority") == "high")

    return {
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "generated": generated,
        "urgent": urgent
    }


def format_date(date_str: str | None) -> str:
    if not date_str or date_str == "-":
        return "-"
    try:
        dt = datetime.fromisoformat(date_str)
        return dt.strftime("%b %d, %Y")
    except:
        return date_str


def get_status_priority_class(status: str, priority: str | None = None) -> str:
    status_classes = {
        "Approved": "bg-emerald-50 text-emerald-700 border border-emerald-200",
        "Generated": "bg-emerald-50 text-emerald-700 border border-emerald-200",
        "Pending": "bg-amber-50 text-amber-700 border border-amber-200",
        "Rejected": "bg-red-50 text-red-700 border border-red-200",
    }

    return status_classes.get(status, "bg-gray-50 text-gray-700 border border-gray-200")