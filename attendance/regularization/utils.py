# selfservice/attendance/regularizations/utils.py

from bson import ObjectId
from datetime import datetime


# ======================================================
# OBJECTID → STRING CONVERT
# ======================================================
def serialize_doc(doc: dict):

    """Mongo document → frontend ready"""

    doc["id"] = str(doc["_id"])
    del doc["_id"]

    return doc


# ======================================================
# SERIALIZE LIST
# ======================================================
def serialize_list(cursor_docs):

    """cursor → list"""

    return [serialize_doc(doc) for doc in cursor_docs]


# ======================================================
# DEFAULT REQUEST DOC
# ======================================================
def build_request_doc(payload: dict, employee_id: str):

    now = datetime.utcnow().isoformat()

    return {
        "employeeId": employee_id,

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
        "reviewed_at": None,
        "notes": None,
    }


# ======================================================
# UPDATE PAYLOAD BUILDER
# ======================================================
def build_update_doc(payload: dict):

    return {
        "date": payload.get("date"),
        "type": payload.get("type"),
        "reason": payload.get("reason"),

        "actual_check_in": payload.get("actual_check_in"),
        "actual_check_out": payload.get("actual_check_out"),

        "regular_check_in": payload.get("regular_check_in"),
        "regular_check_out": payload.get("regular_check_out"),
    }


# ======================================================
# STATS CALCULATOR
# ======================================================
def calculate_stats(records):

    total = pending = approved = rejected = cancelled = 0

    for r in records:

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
        "total_requests": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "cancelled": cancelled,
        "this_month": total,  # simple version
        "approval_rate": approval_rate,
    }


# ======================================================
# SUCCESS RESPONSE
# ======================================================
def success_response(data=None):

    return {
        "success": True,
        "data": data
    }


# ======================================================
# FAIL RESPONSE
# ======================================================
def fail_response(message="Something went wrong"):

    return {
        "success": False,
        "message": message
    }