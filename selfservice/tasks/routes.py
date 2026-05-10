# selfservice/tasks/routes.py
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
import csv
import io
from typing import List, Optional
from datetime import datetime
from bson import ObjectId

from .models import TaskCreate, TaskResponse, TaskBulkComplete
from .utils import get_tasks_collection, task_to_dict, is_task_overdue

from auth import get_current_user
from config import get_db
from selfservice.resignation.models import UserInDB

router = APIRouter(prefix="/tasks", tags=["tasks"])
 

@router.get("/", response_model=dict)
async def list_tasks(
    current_user: UserInDB = Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    project: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sortBy: str = Query("dueDate"),
    sortOrder: str = Query("asc"),
):
    collection = get_tasks_collection()
    
    query = {"assignee.id": current_user.employeeId}  # only my tasks
    
    if status and status != "All":
        query["status"] = status
    if priority and priority != "All":
        query["priority"] = priority
    if project and project != "All":
        query["project"] = project
    if category and category != "All":
        query["category"] = category
    if search:
        query["$or"] = [
            {"title": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}},
        ]

    sort_field = sortBy if sortBy in ["dueDate", "title", "priority", "status", "project"] else "dueDate"
    sort_dir = 1 if sortOrder == "asc" else -1

    skip = (page - 1) * limit
    cursor = collection.find(query).sort(sort_field, sort_dir).skip(skip).limit(limit)
    total = await collection.count_documents(query)

    tasks = [task_to_dict(doc) async for doc in cursor]
    total_pages = (total + limit - 1) // limit if limit else 1

    return {
        "tasks": tasks,
        "page": page,
        "limit": limit,
        "totalCount": total,
        "totalPages": total_pages
    }


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    task_data: TaskCreate,
    current_user: UserInDB = Depends(get_current_user)
):
    collection = get_tasks_collection()
    now = datetime.utcnow()

    doc = {
        **task_data.dict(),
        "assignee": {
            "name": current_user.name,
            "id": current_user.employeeId,
            "avatar": current_user.avatar
        },
        "createdBy": current_user.employeeId,
        "status": "todo",
        "progress": 0,
        "createdAt": now,
        "updatedAt": now,
        "attachments": 0,
        "comments": 0
    }

    # Auto-calculate overdue on creation if due date is past
    if await is_task_overdue(task_data.dueDate, "todo"):
        doc["status"] = "overdue"

    result = await collection.insert_one(doc)
    created_task = await collection.find_one({"_id": result.inserted_id})
    
    return task_to_dict(created_task)


@router.post("/bulk-complete")
async def bulk_complete_tasks(
    payload: TaskBulkComplete,
    current_user: UserInDB = Depends(get_current_user)
):
    collection = get_tasks_collection()
    
    valid_ids = [ObjectId(tid) for tid in payload.taskIds if ObjectId.is_valid(tid)]
    
    if not valid_ids:
        raise HTTPException(400, "No valid task IDs provided")

    result = await collection.update_many(
        {
            "_id": {"$in": valid_ids},
            "assignee.id": current_user.employeeId,
            "status": {"$ne": "completed"}
        },
        {
            "$set": {
                "status": "completed",
                "progress": 100,
                "updatedAt": datetime.utcnow()
            }
        }
    )

    if result.modified_count == 0:
        raise HTTPException(400, "No eligible tasks found to complete")

    return {"message": f"Completed {result.modified_count} tasks successfully"}


@router.get("/export")
async def export_tasks_csv(
    current_user: UserInDB = Depends(get_current_user),
    # same filters as list
    status: Optional[str] = Query(None),
    # ... other filters
):
    # Similar to resignation export – implement CSV streaming
    # (code similar to resignation export – omitted for brevity)
    pass