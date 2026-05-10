# selfservice/tasks/utils.py

from bson import ObjectId
from datetime import datetime


# ================================
# Convert MongoDB document to dict
# ================================
def task_to_dict(doc: dict) -> dict:
    """
    Convert MongoDB document to API response format
    """
    if not doc:
        return {}

    doc["id"] = str(doc["_id"])
    del doc["_id"]

    return doc


# ================================
# Calculate task progress
# ================================
def calculate_progress(subtasks: list) -> int:
    """
    Calculate progress percentage based on completed subtasks
    """
    if not subtasks:
        return 0

    total = len(subtasks)
    completed = sum(1 for s in subtasks if s.get("completed"))

    return int((completed / total) * 100)


# ================================
# Check if task is overdue
# ================================
def is_task_overdue(due_date: str) -> bool:
    """
    Check if task due date is past
    """
    try:
        due = datetime.fromisoformat(due_date)
        return due < datetime.utcnow()
    except:
        return False


# ================================
# Calculate remaining days
# ================================
def days_remaining(due_date: str) -> int:
    """
    Calculate number of days remaining until due date
    """
    try:
        due = datetime.fromisoformat(due_date)
        delta = due - datetime.utcnow()
        return delta.days
    except:
        return 0