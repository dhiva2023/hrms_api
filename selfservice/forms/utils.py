# C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\forms\utils.py

from datetime import datetime
from typing import Dict, Any, Optional
from bson import ObjectId


def form_to_dict(doc: Dict[str, Any]) -> Dict[str, Any]:
    doc_id = str(doc["_id"]) if "_id" in doc else None

    assigned_date = doc.get("assignedDate") or doc.get("createdAt")
    if isinstance(assigned_date, datetime):
        assigned_date = assigned_date.isoformat()
    elif assigned_date:
        assigned_date = str(assigned_date)

    due_date = doc.get("dueDate")
    if isinstance(due_date, datetime):
        due_date = due_date.isoformat()
    elif due_date:
        due_date = str(due_date)

    submitted_date = doc.get("submittedDate")
    if isinstance(submitted_date, datetime):
        submitted_date = submitted_date.isoformat()
    elif submitted_date:
        submitted_date = str(submitted_date)

    last_modified = doc.get("updatedAt") or doc.get("updated_at")
    if isinstance(last_modified, datetime):
        last_modified = last_modified.isoformat()
    elif last_modified:
        last_modified = str(last_modified)

    return {
        "id": doc_id,
        "name": doc.get("name", "Untitled Form"),
        "category": doc.get("category", "Other"),
        "status": doc.get("status", "Not Started"),
        "lastModified": last_modified,
        "dueDate": due_date,
        "progress": doc.get("progress", 0),
        "description": doc.get("description", ""),
        "priority": doc.get("priority", "medium"),
        "employeeName": doc.get("employeeName", "Unknown"),
        "employeeId": doc.get("employeeId", "N/A"),
        "department": doc.get("department", "N/A"),
        "assignedDate": assigned_date,
        "submittedDate": submitted_date,
        "isOverdue": doc.get("isOverdue", False),
        "daysRemaining": doc.get("daysRemaining"),
        "formLink": doc.get("formLink", f"/dashboard/selfservice/forms/{doc_id}"),
        "reviewer": doc.get("reviewer"),
        "reviewerNotes": doc.get("reviewerNotes"),
        "formTemplateId": doc.get("formTemplateId")
    }


def template_to_dict(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a form_templates MongoDB document to a JSON-serializable dict."""
    doc_id = str(doc["_id"]) if "_id" in doc else None

    created_at = doc.get("createdAt")
    if isinstance(created_at, datetime):
        created_at = created_at.isoformat()

    updated_at = doc.get("updatedAt")
    if isinstance(updated_at, datetime):
        updated_at = updated_at.isoformat()

    # Normalize fields list
    fields = []
    for f in doc.get("fields", []):
        fields.append({
            "id": f.get("id", ""),
            "label": f.get("label", ""),
            "type": f.get("type", "text"),
            "required": f.get("required", False),
            "options": f.get("options") or []
        })

    return {
        "id": doc_id,
        "name": doc.get("name", "Untitled Template"),
        "category": doc.get("category", "Other"),
        "description": doc.get("description", ""),
        "requiresApproval": doc.get("requiresApproval", False),
        "mandatorySubmission": doc.get("mandatorySubmission", False),
        "defaultDueDays": doc.get("defaultDueDays", 7),
        "fields": fields,
        "isActive": doc.get("isActive", True),
        "createdBy": doc.get("createdBy"),
        "createdAt": created_at,
        "updatedAt": updated_at,
        "totalSubmissions": doc.get("totalSubmissions", 0)
    }


def calculate_progress(doc: Dict[str, Any]) -> int:
    fields = doc.get("fields", [])
    if not fields:
        return 0

    required_fields = [f for f in fields if f.get("required", False)]
    if not required_fields:
        return 0

    return doc.get("progress", 60)


def is_overdue(due_date_str: Optional[Any]) -> bool:
    if not due_date_str:
        return False

    try:
        if isinstance(due_date_str, str):
            due_date = datetime.fromisoformat(due_date_str.replace("Z", "+00:00"))
        elif isinstance(due_date_str, datetime):
            due_date = due_date_str
        else:
            return False

        now = datetime.utcnow()
        return due_date < now
    except (ValueError, TypeError):
        return False


def calculate_days_remaining(due_date_str: Optional[Any]) -> Optional[int]:
    if not due_date_str:
        return None

    try:
        if isinstance(due_date_str, str):
            due_date = datetime.fromisoformat(due_date_str.replace("Z", "+00:00"))
        elif isinstance(due_date_str, datetime):
            due_date = due_date_str
        else:
            return None

        now = datetime.utcnow()
        delta = due_date - now
        return max(0, delta.days)
    except (ValueError, TypeError):
        return None