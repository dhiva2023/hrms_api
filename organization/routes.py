# organization/routes.py
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query
from datetime import datetime
from typing import Optional
import json
import logging

from signup.utils import trial_collection

from .models import OrganizationResponse, OrganizationBase
from .utils import get_organization_collection  

router = APIRouter()
logger = logging.getLogger(__name__)

async def get_domain_id_by_email(email: str) -> str:
    """
    Get the domain_id of an existing trial signup.
    Raises 404 if the email is not signed up yet.
    """
    coll = trial_collection()
    user = await coll.find_one({"email": email}, {"domain_id": 1})
    if not user or not user.get("domain_id"):
        raise HTTPException(status_code=404, detail="Email not registered for trial")
    return user["domain_id"]

@router.get("/domain-from-email")
async def get_domain_from_email(email: str = Query(...)):
    domain_id = await get_domain_id_by_email(email)
    return {"domain_id": domain_id}

@router.post("/save", response_model=OrganizationResponse)
async def save_organization(
    domain_id: str = Form(...),
    email: str = Form(...),
    organization_data: str = Form(...),
    logo: Optional[UploadFile] = File(None)
):
    if not organization_data or not organization_data.strip():
        raise HTTPException(status_code=400, detail="organization_data is required")

    try:
        org_dict = json.loads(organization_data)
        if not isinstance(org_dict, dict):
            raise ValueError("organization_data must be a JSON object")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    if "organization_name" not in org_dict:
        raise HTTPException(status_code=400, detail="organization_name is required")


    collection = get_organization_collection()


    existing = await collection.find_one({"$or": [{"domain_id": domain_id}, {"email": email}]})

    now = datetime.utcnow()
    org_data = {
        **org_dict,
        "domain_id": domain_id,
        "email": email,
        "updated_at": now
    }

    if logo and logo.filename:
        try:
            logo_content = await logo.read()
            org_data["logo_filename"] = logo.filename
            org_data["logo_size"] = len(logo_content)
            if not logo.content_type.startswith("image/"):
                raise HTTPException(status_code=400, detail="Logo must be an image file")
        except Exception as e:
            logger.error(f"Logo error: {e}")
            raise HTTPException(status_code=400, detail="Failed to process logo")

    if existing:
        await collection.update_one({"_id": existing["_id"]}, {"$set": org_data})
        org_data["id"] = str(existing["_id"])
        org_data["created_at"] = existing.get("created_at", now)
    else:
        org_data["created_at"] = now
        result = await collection.insert_one(org_data)
        org_data["id"] = str(result.inserted_id)

    return org_data


@router.patch("/{domain_id}/{email}", response_model=OrganizationResponse)
async def patch_organization(domain_id: str, email: str, payload: OrganizationBase):
    collection = get_organization_collection()
    existing = await collection.find_one({"email": email, "domain_id": domain_id})

    if not existing:
        raise HTTPException(status_code=404, detail="")

    update_data = {k: v for k, v in payload.dict().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()

    await collection.update_one({"_id": existing["_id"]}, {"$set": update_data})

    updated = await collection.find_one({"_id": existing["_id"]})
    updated["id"] = str(updated["_id"])
    return updated


@router.get("/", response_model=list[OrganizationResponse])
async def get_all_organizations():
    collection = get_organization_collection()
    data = await collection.find().to_list(length=100)

    for item in data:
        item["id"] = str(item["_id"])

    return data


@router.get("/{domain_id}/{email}", response_model=OrganizationResponse)
async def get_organization_by_domain_and_email(domain_id: str, email: str):
    """
    Fetch organization by domain_id AND email (for setup flow)
    """
    collection = get_organization_collection()
    org = await collection.find_one({"domain_id": domain_id, "email": email})

    if not org:
        raise HTTPException(status_code=404, detail="")

    org["id"] = str(org["_id"])
    return org