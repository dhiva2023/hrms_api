from fastapi import APIRouter, HTTPException, Form
from datetime import datetime
import json
import logging
from bson import ObjectId

from signup.routes import COUNTRY_CODES

from .models import LocalSettingsBase, LocalSettingsCreate, LocalSettingsResponse
from .utils import get_local_settings_collection

router = APIRouter()
logger = logging.getLogger(__name__)
from .utils import get_local_settings_collection, generate_country_codes_with_currency

@router.get("/countries")
async def get_all_countries():
    """Return all countries with phone codes and currency"""
    return generate_country_codes_with_currency()


@router.post("/save", response_model=LocalSettingsResponse)
async def save_local_settings(
    domain_id: str = Form(...),
    email: str = Form(...),
    settings_data: str = Form(...)
):
    if not settings_data.strip():
        raise HTTPException(status_code=400, detail="settings_data is required")

    try:
        settings_dict = json.loads(settings_data)
        if not isinstance(settings_dict, dict):
            raise ValueError("settings_data must be a JSON object")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    collection = get_local_settings_collection()

    existing = await collection.find_one({"domain_id": domain_id, "email": email})
    now = datetime.utcnow()

    settings_dict.update({
        "domain_id": domain_id,
        "email": email,
        "updated_at": now
    })

    if existing:
        await collection.update_one({"_id": existing["_id"]}, {"$set": settings_dict})
        settings_dict["id"] = str(existing["_id"])
        settings_dict["created_at"] = existing.get("created_at", now)
    else:
        settings_dict["created_at"] = now
        result = await collection.insert_one(settings_dict)
        settings_dict["id"] = str(result.inserted_id)

    return settings_dict


@router.patch("/{domain_id}/{email}", response_model=LocalSettingsResponse)
async def patch_local_settings(domain_id: str, email: str, payload: LocalSettingsBase):
    collection = get_local_settings_collection()
    existing = await collection.find_one({"email": email, "domain_id": domain_id})

    if not existing:
        raise HTTPException(status_code=404, detail="") 
    

    update_data = {k: v for k, v in payload.dict().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()

    await collection.update_one({"_id": existing["_id"]}, {"$set": update_data})

    updated = await collection.find_one({"_id": existing["_id"]})
    updated["id"] = str(updated["_id"])
    return updated


@router.get("/", response_model=list[LocalSettingsResponse])
async def get_all_local_settings():
    collection = get_local_settings_collection()
    data = await collection.find().to_list(length=100)

    for item in data:
        item["id"] = str(item["_id"])

    return data


@router.get("/{domain_id}/{email}", response_model=LocalSettingsResponse)
async def get_local_settings_by_domain_email(domain_id: str, email: str):
    collection = get_local_settings_collection()
    settings = await collection.find_one({"domain_id": domain_id, "email": email})
    if not settings:
        raise HTTPException(status_code=404, detail="")

    settings["id"] = str(settings["_id"])
    return settings
