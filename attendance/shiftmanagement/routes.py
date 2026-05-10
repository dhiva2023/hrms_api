# import os
# from fastapi import APIRouter, Depends, HTTPException, Request
# from motor.motor_asyncio import AsyncIOMotorClient
# from attendance.shiftmanagement.models import ShiftCreate
# from envconfig.settings import get_settings

# settings = get_settings()

# router = APIRouter()
# MONGO_URI = settings.MONGO_URI
# DB_NAME = "test_db"
# router = APIRouter()
# _mongo_client = AsyncIOMotorClient(MONGO_URI)
# client = AsyncIOMotorClient(MONGO_URI)

# async def get_tenant_db(request: Request):
#     db = _mongo_client[request.state.tenant]
#     return db

# def serialize_doc(doc):
#     doc["_id"] = str(doc["_id"])
#     return doc

# @router.post("/create-shift")
# async def create_shift(
#     payload: ShiftCreate,
#     db = Depends(get_tenant_db)
# ):
#     shift_dict = payload.dict()

#     result = await db["shifts"].insert_one(shift_dict)

#     return {
#         "message": "Shift created successfully",
#         "id": str(result.inserted_id)
#     }

# @router.get("/shift-requests")
# async def get_shift_requests(db = Depends(get_tenant_db)):
#     try:
#         collection = db["shifts"]
#         data = await collection.find().to_list(length=None)
#         return {
#             "status": "success",
#             "count": len(data),
#             "data": [serialize_doc(doc) for doc in data]        
#         }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
    
    
# from fastapi import APIRouter, Depends, Request
# from motor.motor_asyncio import AsyncIOMotorClient
# from attendance.shiftmanagement.models import ShiftCreate
# from envconfig.settings import get_settings

# settings = get_settings()

# router = APIRouter()

# MONGO_URI = settings.MONGO_URI
# DB_NAME = "test_db"

# # Single Mongo client (no duplicates)
# _mongo_client = AsyncIOMotorClient(MONGO_URI)


# # ✅ Tenant DB Dependency (safe fallback added)
# async def get_tenant_db(request: Request):
#     tenant = getattr(request.state, "tenant", DB_NAME)  # fallback
#     return _mongo_client[tenant]


# # ✅ Safe serializer
# def serialize_doc(doc):
#     return {
#         **doc,
#         "_id": str(doc["_id"]) if "_id" in doc else None
#     }

# @router.post("/create-shift")
# async def create_shift(
#     payload: ShiftCreate,
#     db=Depends(get_tenant_db)
# ):
#     shift_dict = payload.dict()

#     result = await db["shifts"].insert_one(shift_dict)

#     return {
#         "status": "success",
#         "message": "Shift created successfully",
#         "id": str(result.inserted_id)
#     }

# @router.get("/shift-requests")
# async def get_shift_requests(db=Depends(get_tenant_db)):
#     collection = db["shifts"]
#     data = await collection.find().to_list(length=None)
#     return {
#         "status": "success",
#         "count": len(data),
#         "data": [serialize_doc(doc) for doc in data]
#     }

# deekseek
from fastapi import APIRouter, Depends, Request, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorClient
from attendance.shiftmanagement.models import ShiftCreate, ShiftUpdate
from envconfig.settings import get_settings
from bson import ObjectId
from typing import Optional, List
from datetime import datetime, timezone

settings = get_settings()
router = APIRouter()

MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

_mongo_client = AsyncIOMotorClient(MONGO_URI)

async def get_tenant_db(request: Request):
    tenant = getattr(request.state, "tenant", DB_NAME)
    return _mongo_client[tenant]

def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable format"""
    if not doc:
        return None
    return {
        **doc,
        "_id": str(doc["_id"]) if "_id" in doc else None
    }

# ============ CORRECTED CREATE SHIFT ============
@router.post("/create-shift")
async def create_shift(
    payload: ShiftCreate,
    db=Depends(get_tenant_db)
):
    try:
        shift_dict = payload.dict()
        
        # Add timestamps
        from datetime import datetime
        shift_dict["created_at"] = shift_dict["created_at"].astimezone(timezone.utc)
        shift_dict["updated_at"] = shift_dict["updated_at"].astimezone(timezone.utc)
        shift_dict["assigned_count"] = 0
        
        result = await db["shifts"].insert_one(shift_dict)
        
        # RETURN success=True so frontend knows it worked
        return {
            "success": True,  # <-- IMPORTANT: frontend checks this!
            "status": "success",
            "message": "Shift created successfully",
            "data": {
                "id": str(result.inserted_id)
            }
        }
    except Exception as e:
        return {
            "success": False,  # <-- Frontend will show error and keep modal open
            "status": "error",
            "message": f"Failed to create shift: {str(e)}"
        }

# ============ CORRECTED GET SHIFTS (with pagination) ============
@router.get("/shifts")
async def get_shifts(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    sortBy: str = "name",
    sortOrder: str = "asc",
    department: str = "",
    search: str = "",
    db=Depends(get_tenant_db)
):
    try:
        collection = db["shifts"]
        filter_query = {"is_active": True} 
        
        # Build filter
        filter_query = {}
        
        # Search by name or code
        if search:
            filter_query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"code": {"$regex": search, "$options": "i"}}
            ]
        
        # Filter by department
        if department:
            filter_query["department_id"] = department
        
        # Get total count
        total_count = await collection.count_documents(filter_query)
        
        # Build sort
        sort_direction = 1 if sortOrder == "asc" else -1
        
        # Get paginated data
        cursor = collection.find(filter_query).sort(sortBy, sort_direction).skip((page - 1) * limit).limit(limit)
        data = await cursor.to_list(length=limit)
        
        # Convert ObjectId to string
        serialized_data = [serialize_doc(doc) for doc in data]
        
        return {
            "success": True,
            "status": "success",
            "data": serialized_data,
            "totalCount": total_count,
            "totalPages": (total_count + limit - 1) // limit,
            "currentPage": page
        }
    except Exception as e:
        return {
            "success": False,
            "status": "error",
            "message": str(e),
            "data": []
        }

# ============ GET SHIFT BY ID (for editing) ============
@router.get("/shifts/{shift_id}")
async def get_shift_by_id(
    shift_id: str,
    db=Depends(get_tenant_db)
):
    try:
        if not ObjectId.is_valid(shift_id):
            return {"success": False, "message": "Invalid shift ID"}
        
        doc = await db["shifts"].find_one({"_id": ObjectId(shift_id)})
        
        if not doc:
            return {"success": False, "message": "Shift not found"}
        
        return {
            "success": True,
            "data": serialize_doc(doc)
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

# ============ UPDATE SHIFT ============
@router.put("/shifts/{shift_id}")
async def update_shift(
    shift_id: str,
    payload: ShiftCreate,
    db=Depends(get_tenant_db)
):
    try:
        if not ObjectId.is_valid(shift_id):
            return {"success": False, "message": "Invalid shift ID"}
        
        from datetime import datetime
        update_dict = payload.dict()
        update_dict["updated_at"] = datetime.utcnow()
        
        result = await db["shifts"].update_one(
            {"_id": ObjectId(shift_id)},
            {"$set": update_dict}
        )
        
        if result.modified_count == 0:
            return {"success": False, "message": "Shift not found or no changes made"}
        
        return {
            "success": True,
            "message": "Shift updated successfully"
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

# Add this to your router.py
@router.patch("/shifts/{shift_id}/toggle-status")
async def toggle_shift_status(
    shift_id: str,
    db=Depends(get_tenant_db)
):
    """
    Toggle shift active status (active ↔ inactive)
    Instead of deleting, just change is_active flag
    """
    try:
        from datetime import datetime
        from bson import ObjectId
        
        # Validate ObjectId
        if not ObjectId.is_valid(shift_id):
            return {
                "success": False,
                "message": "Invalid shift ID format"
            }
        
        # Find the shift first
        shift = await db["shifts"].find_one({"_id": ObjectId(shift_id)})
        
        if not shift:
            return {
                "success": False,
                "message": "Shift not found"
            }
        
        # Toggle the is_active status
        current_status = shift.get("is_active", False)
        new_status = not current_status
        
        # Update the shift
        result = await db["shifts"].update_one(
            {"_id": ObjectId(shift_id)},
            {
                "$set": {
                    "is_active": new_status,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        if result.modified_count == 0:
            return {
                "success": False,
                "message": "Failed to update shift status"
            }
        
        return {
            "success": True,
            "message": f"Shift {'activated' if new_status else 'deactivated'} successfully",
            "data": {
                "id": shift_id,
                "is_active": new_status
            }
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Error toggling shift status: {str(e)}"
        }


# Optional: Get all inactive shifts endpoint
@router.get("/shifts/inactive")
async def get_inactive_shifts(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    sortBy: str = "name",
    sortOrder: str = "asc",
    department: str = "",
    search: str = "",
    db=Depends(get_tenant_db)
):
    try:
        collection = db["shifts"]

        filter_query = {"is_active": False}

        if search:
            filter_query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"code": {"$regex": search, "$options": "i"}}
            ]

        if department:
            filter_query["department_id"] = department

        total_count = await collection.count_documents(filter_query)
        sort_direction = 1 if sortOrder == "asc" else -1

        cursor = collection.find(filter_query).sort(sortBy, sort_direction).skip((page - 1) * limit).limit(limit)
        data = await cursor.to_list(length=limit)

        serialized_data = [serialize_doc(doc) for doc in data]

        return {
            "success": True,
            "data": serialized_data,
            "totalCount": total_count,
            "totalPages": (total_count + limit - 1) // limit,
            "currentPage": page
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e),
            "data": []
        }