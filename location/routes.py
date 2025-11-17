import io
from typing import List, Optional
from fastapi import APIRouter, Body, HTTPException, Form, Path, UploadFile, File
from datetime import datetime
import json
import logging
from bson import ObjectId
import pandas as pd
import os
import aiofiles

from .models import ActivateResponse, LocationBase, LocationResponse
from .utils import get_locations_collection

router = APIRouter()
logger = logging.getLogger(__name__)

# Configure logging to include more details
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

@router.post("/save", response_model=LocationResponse)
async def save_location(
    domain_id: str = Form(...),
    email: str = Form(...),
    location_data: str = Form(...),
    image: Optional[UploadFile] = File(None),
):
    """Create or update a location"""
    if not location_data.strip():
        raise HTTPException(status_code=400, detail="location_data is required")

    try:
        data = json.loads(location_data)
        if not isinstance(data, dict):
            raise ValueError("location_data must be a JSON object")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    collection = get_locations_collection()
    now = datetime.utcnow()

    image_url = None
    if image and image.filename:
        # Define upload directory
        upload_dir = "Uploads/locations"
        os.makedirs(upload_dir, exist_ok=True)
        # Generate unique filename
        timestamp = now.strftime("%Y%m%d_%H%M%S")
        file_extension = image.filename.rsplit(".", 1)[-1] if "." in image.filename else "jpg"
        filename = f"{timestamp}_{domain_id}_{email}.{file_extension}"
        file_path = os.path.join(upload_dir, filename)

        # Save the file
        async with aiofiles.open(file_path, "wb") as f:
            content = await image.read()
            await f.write(content)





    data.update({
        "domain_id": domain_id,
        "email": email,
        "updated_at": now,
    })
    if image_url:
        data["image"] = image_url
    elif "image" not in data:
        data["image"] = None

    # Check if updating an existing location
    if "id" in data and data["id"]:
        try:
            obj_id = ObjectId(data["id"])
        except:
            raise HTTPException(status_code=400, detail="Invalid location ID")

        existing = await collection.find_one({
            "_id": obj_id,
            "domain_id": domain_id,
            "email": email
        })
        if not existing:
            raise HTTPException(status_code=404, detail="Location not found")

        # Update existing location
        update_dict = {k: v for k, v in data.items() if k != "id"}
        await collection.update_one({"_id": obj_id}, {"$set": update_dict})
        updated = await collection.find_one({"_id": obj_id})
        updated["id"] = str(updated["_id"])
        logger.info(f"Updated location {data['id']} for domain {domain_id}")
        return updated
    else:
        # Create new location
        data["created_at"] = now
        data["is_active"] = data.get("is_active", True)
        result = await collection.insert_one(data)
        inserted = await collection.find_one({"_id": result.inserted_id})
        inserted["id"] = str(inserted["_id"])
        logger.info(f"Created new location {inserted['id']} for domain {domain_id}")
        return inserted

@router.get("/", response_model=list[LocationResponse])
async def get_all_locations(domain_id: str, email: str):
    """Get all locations for a domain and email"""
    collection = get_locations_collection()
    cursor = collection.find({"domain_id": domain_id, "email": email})
    data = await cursor.to_list(length=100)

    for item in data:
        item["id"] = str(item["_id"])

    return data

@router.get("/{domain_id}/{email}/{location_id}", response_model=LocationResponse)
async def get_location_by_id(domain_id: str, email: str, location_id: str):
    """Get a specific location by ID"""
    collection = get_locations_collection()
    try:
        obj_id = ObjectId(location_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid location ID")

    location = await collection.find_one({"_id": obj_id, "domain_id": domain_id, "email": email})

    if not location:
        logger.error(f"Location not found: _id={location_id}, domain_id={domain_id}, email={email}")
        raise HTTPException(status_code=404, detail="Location not found")

    location["id"] = str(location["_id"])
    return location

@router.patch("/{domain_id}/{email}/{location_id}/activate", response_model=ActivateResponse)
async def activate_location(
    domain_id: str = Path(..., description="Domain ID"),
    email: str = Path(..., description="User email"),
    location_id: str = Path(..., description="Location ID to activate")
):
    """Activate a deactivated location"""
    collection = get_locations_collection()
    
    try:
        obj_id = ObjectId(location_id)
    except:
        logger.error(f"Invalid location ID: {location_id}")
        raise HTTPException(status_code=400, detail="Invalid location ID")

    # Check if location exists
    existing = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id,
        "email": email
    })
    
    if not existing:
        logger.error(f"Location not found for activation: _id={location_id}, domain_id={domain_id}, email={email}")
        raise HTTPException(status_code=404, detail="Location not found")

    # Update to activate
    result = await collection.update_one(
        {"_id": obj_id},
        {"$set": {"is_active": True, "updated_at": datetime.utcnow()}}
    )

    if result.modified_count == 0:
        # Check if it's already active
        if existing.get("is_active") == True:
            logger.info(f"Location already active: _id={location_id}")
            return ActivateResponse(success=True, message="Location is already active")
        logger.warning(f"No changes made during activation: _id={location_id}")
        raise HTTPException(status_code=400, detail="Failed to activate location")

    logger.info(f"Activated location: _id={location_id}, domain_id={domain_id}, email={email}")
    return ActivateResponse(success=True, message="Location activated successfully")

@router.delete("/{domain_id}/{admin_email}/bulk-delete", summary="Bulk deactivate locations by IDs")
async def bulk_delete_locations(
    domain_id: str = Path(..., description="Domain ID of the organization"),
    admin_email: str = Path(..., description="Admin email of the domain"),
    location_ids: List[str] = Body(..., embed=True, description="List of location IDs to deactivate"),
):
    """
    Soft delete (deactivate) multiple location records by setting `is_active = False`.
    """
    try:
        collection = get_locations_collection()

        object_ids = []
        invalid_ids = []

        for lid in location_ids:
            if ObjectId.is_valid(lid):
                object_ids.append(ObjectId(lid))
            else:
                invalid_ids.append(lid)

        if invalid_ids:
            logger.error(f"Invalid ObjectIds: {invalid_ids}")
            raise HTTPException(
                status_code=400,
                detail=f"Invalid ObjectId format for IDs: {', '.join(invalid_ids)}"
            )

        # Update locations to set is_active = False
        result = await collection.update_many(
            {
                "_id": {"$in": object_ids},
                "domain_id": domain_id,
                "email": admin_email
            },
            {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
        )

        if result.modified_count == 0:
            logger.error(f"No locations found for bulk deactivation: domain_id={domain_id}, email={admin_email}, ids={location_ids}")
            raise HTTPException(
                status_code=404,
                detail="No matching locations found for the given domain and IDs"
            )

        logger.info(f"Deactivated {result.modified_count} locations for domain_id={domain_id}, email={admin_email}")
        
        return {
            "success": True,
            "message": f"Successfully deactivated {result.modified_count} locations",
            "domain_id": domain_id,
            "deactivated_count": result.modified_count,
            "deactivated_ids": [str(oid) for oid in object_ids],
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Error in bulk deactivating locations: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to deactivate locations: {str(e)}"
        )