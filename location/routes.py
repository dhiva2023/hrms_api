
import io
from typing import Optional
from fastapi import APIRouter, HTTPException, Form, Query, UploadFile, File
from datetime import datetime
import json
import logging
from bson import ObjectId
import pandas as pd

from .models import LocationBase, LocationResponse

from .utils import get_locations_collection

router = APIRouter()
logger = logging.getLogger(__name__)



@router.post("/save", response_model=LocationResponse)
async def save_location(
    domain_id: str = Form(...),
    email: str = Form(...),
    location_data: str = Form(...),
    image: Optional[UploadFile] = File(None),
):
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
 
        image_url = f"/uploads/locations/{image.filename}"
  

    data.update({
        "domain_id": domain_id,
        "email": email,
        "updated_at": now,
    })
    if image_url:
        data["image"] = image_url

    existing = await collection.find_one({"domain_id": domain_id, "email": email, "name": data["name"]})

    if existing:
        await collection.update_one({"_id": existing["_id"]}, {"$set": data})
        data["id"] = str(existing["_id"])
        data["created_at"] = existing.get("created_at", now)
    else:
        data["created_at"] = now
        result = await collection.insert_one(data)
        data["id"] = str(result.inserted_id)

    return data


@router.patch("/{domain_id}/{admin_email}/{loc_id}", response_model=LocationResponse)
async def patch_location(
    domain_id: str,
    admin_email: str, 
    loc_id: str,
    payload: LocationBase  
):
    collection = get_locations_collection()
    
    try:
        obj_id = ObjectId(loc_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid location ID")
 
    existing = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id,
        "email": admin_email  
    })

    if not existing:
        raise HTTPException(status_code=404, detail="Location not found")
 

    update_data = payload.dict(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()


    if "is_active" in update_data:
        state = "activated" if update_data["is_active"] else "deactivated"
        logger.info(f"Location {loc_id} has been {state}.")

    await collection.update_one({"_id": obj_id}, {"$set": update_data})

    updated = await collection.find_one({"_id": obj_id})
    if not updated:
        raise HTTPException(status_code=404, detail="Location not found after update")
        
    updated["id"] = str(updated["_id"])
    return updated


@router.get("/", response_model=list[LocationResponse])
async def get_all_locations(domain_id: str, email: str):
    collection = get_locations_collection()
    cursor = collection.find({"domain_id": domain_id, "email": email})
    data = await cursor.to_list(length=100)

    for item in data:
        item["id"] = str(item["_id"])

    return data


@router.get("/{domain_id}/{email}/{location_id}", response_model=LocationResponse)
async def get_location_by_id(domain_id: str, email: str, location_id: str):
    collection = get_locations_collection()
    obj_id = ObjectId(location_id)
    location = await collection.find_one({"_id": obj_id, "domain_id": domain_id, "email": email})

    if not location:
        raise HTTPException(status_code=404, detail="Location not found")

    location["id"] = str(location["_id"])
    return location
@router.post("/import-locations", summary="Bulk import locations")
async def import_locations_file(
    file: UploadFile = File(...),
    domain_id: str = Query(...),
    admin_email: str = Query(...),
):
    """
    Import locations from CSV or JSON file.
    Required fields: name, city, country, contactName, mobileNumber, postalCode, timeZone, address
    Optional fields: image, isPrimary, syncEnabled, locationType, is_active
    """
    try:
        collection = get_locations_collection()
        content = await file.read()


        try:
            data = json.loads(content.decode("utf-8"))
            if not isinstance(data, list):
                raise ValueError("JSON data must be an array")
            df = pd.DataFrame(data)
        except Exception:
            file.file.seek(0)
            df = pd.read_csv(io.BytesIO(content))

        df.columns = df.columns.str.strip().str.replace('"', '').str.replace("'", "").str.lower()


        column_mapping = {
            "name": ["name", "location_name", "branch_name"],
            "city": ["city", "town"],
            "country": ["country", "nation"],
            "contactName": ["contactname", "contact_name", "person", "manager"],
            "mobileNumber": ["mobilenumber", "mobile_number", "phone", "contact_no", "phone_number"],
            "postalCode": ["postalcode", "zip", "zip_code"],
            "timeZone": ["timezone", "time_zone"],
            "address": ["address", "full_address", "location_address"],
            "image": ["image", "photo", "picture"],
            "isPrimary": ["isprimary", "primary"],
            "syncEnabled": ["syncenabled", "sync", "sync_enabled"],
            "locationType": ["locationtype", "type", "loc_type"],
            "is_active": ["is_active", "active", "status"],
        }


        actual_columns = {}
        for std_field, possible_names in column_mapping.items():
            for name in possible_names:
                if name in df.columns:
                    actual_columns[std_field] = name
                    break


        required_fields = [
            "name", "city", "country", "contactName", "mobileNumber", "postalCode", "timeZone", "address"
        ]
        missing_fields = [f for f in required_fields if f not in actual_columns]
        if missing_fields:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required fields: {missing_fields}. Found columns: {list(df.columns)}"
            )

        now = datetime.utcnow()
        imported_count = 0
        updated_count = 0
        errors = []

        for index, row in df.iterrows():
            try:
                name = str(row[actual_columns["name"]]).strip()
                city = str(row[actual_columns["city"]]).strip()
                country = str(row[actual_columns["country"]]).strip()
                contactName = str(row[actual_columns["contactName"]]).strip()
                mobileNumber = str(row[actual_columns["mobileNumber"]]).strip()
                postalCode = str(row[actual_columns["postalCode"]]).strip()
                timeZone = str(row[actual_columns["timeZone"]]).strip()
                address = str(row[actual_columns["address"]]).strip()

                if not all([name, city, country, contactName, mobileNumber, postalCode, timeZone, address]):
                    errors.append(f"Row {index+1}: Missing required fields")
                    continue

                image = str(row[actual_columns["image"]]).strip() if "image" in actual_columns else None
                isPrimary = bool(row[actual_columns["isPrimary"]]) if "isPrimary" in actual_columns else False
                syncEnabled = bool(row[actual_columns["syncEnabled"]]) if "syncEnabled" in actual_columns else False
                locationType = str(row[actual_columns["locationType"]]).strip() if "locationType" in actual_columns else "office"

                is_active = True
                if "is_active" in actual_columns:
                    val = row[actual_columns["is_active"]]
                    if isinstance(val, bool):
                        is_active = val
                    elif isinstance(val, str):
                        is_active = val.lower() in ["true", "yes", "1", "active"]
                    elif isinstance(val, (int, float)):
                        is_active = bool(val)

                location_data = {
                    "name": name,
                    "city": city,
                    "country": country,
                    "contactName": contactName,
                    "mobileNumber": mobileNumber,
                    "postalCode": postalCode,
                    "timeZone": timeZone,
                    "address": address,
                    "image": image,
                    "isPrimary": isPrimary,
                    "syncEnabled": syncEnabled,
                    "locationType": locationType,
                    "is_active": is_active,
                    "domain_id": domain_id,
                    "email": admin_email,
                    "created_at": now,
                    "updated_at": now,
                }

                existing = await collection.find_one({
                    "domain_id": domain_id,
                    "name": name
                })

                if existing:
                    await collection.update_one({"_id": existing["_id"]}, {"$set": location_data})
                    updated_count += 1
                else:
                    await collection.insert_one(location_data)
                    imported_count += 1

            except Exception as e:
                errors.append(f"Row {index+1}: {str(e)}")
                continue

        return {
            "message": "Import completed successfully",
            "summary": {
                "imported": imported_count,
                "updated": updated_count,
                "total_processed": imported_count + updated_count,
                "errors": len(errors),
            },
            "errors": errors[:10],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")
