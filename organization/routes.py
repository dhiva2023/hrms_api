import os
import uuid
import random
import string
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form, Query, requests
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime
from typing import Optional
import json
import logging
import httpx  
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form, Query
import uuid
import random
import string
import urllib.parse
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
import httpx
from pymongo.collection import Collection

from signup.utils import trial_collection


from signup.utils import trial_collection
from .models import OrganizationResponse, OrganizationBase
from .utils import get_organization_collection

router = APIRouter()
logger = logging.getLogger(__name__) 

STATIC_DIR = "uploads"
UPLOADS_DIR = os.path.join(STATIC_DIR, "logos")
os.makedirs(UPLOADS_DIR, exist_ok=True)
router = APIRouter()

@router.post("/save", response_model=OrganizationResponse)
async def save_organization(
    request: Request,
    domain_id: str = Form(...),
    email: str = Form(...),
    organization_data: str = Form(...),
    logo: Optional[UploadFile] = File(None)
):
    logger.info(f"Received organization_data: {organization_data}")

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
            if not logo.content_type.startswith("image/"):
                raise HTTPException(status_code=400, detail="Logo must be an image file")

            logo_content = await logo.read()
            if len(logo_content) > 2 * 1024 * 1024:
                raise HTTPException(status_code=400, detail="Logo size exceeds 2MB limit")

            file_extension = logo.filename.split('.')[-1].lower()
            if file_extension not in ['png', 'jpg', 'jpeg']:
                raise HTTPException(status_code=400, detail="Logo must be PNG, JPG, or JPEG")

            unique_filename = f"{uuid.uuid4()}.{file_extension}"
            file_path = os.path.join(UPLOADS_DIR, unique_filename)

            with open(file_path, "wb") as f:
                f.write(logo_content)

            org_data["logo_filename"] = unique_filename
            # ← BEST PRACTICE: Return relative path only
            org_data["logo_url"] = f"/static/logos/{unique_filename}"
            org_data["logo_size"] = len(logo_content)
            logger.info(f"Logo saved: {org_data['logo_url']}")

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Logo processing error: {e}")
            raise HTTPException(status_code=400, detail=f"Failed to process logo file: {str(e)}")

    if existing:
        if not logo and existing.get("logo_url"):
            org_data["logo_url"] = existing["logo_url"]
            org_data["logo_filename"] = existing.get("logo_filename")
            org_data["logo_size"] = existing.get("logo_size")

        await collection.update_one({"_id": existing["_id"]}, {"$set": org_data})
        org_data["id"] = str(existing["_id"])
        org_data["created_at"] = existing.get("created_at", now)
    else:
        org_data["created_at"] = now
        result = await collection.insert_one(org_data)
        org_data["id"] = str(result.inserted_id)

    logger.info(f"Returning organization data: {org_data}")
    return OrganizationResponse(**org_data)
@router.patch("/{domain_id}/{email}", response_model=OrganizationResponse)
async def patch_organization(domain_id: str, email: str, payload: OrganizationBase):
    collection = get_organization_collection()
    existing = await collection.find_one({"email": email, "domain_id": domain_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Organization not found")
    update_data = {k: v for k, v in payload.dict(exclude_unset=True).items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    await collection.update_one({"_id": existing["_id"]}, {"$set": update_data})
    updated = await collection.find_one({"_id": existing["_id"]})
    updated["id"] = str(updated["_id"])
    logger.info(f"Returning updated organization data: {updated}")
    return OrganizationResponse(**updated)
@router.get("/", response_model=list[OrganizationResponse])
async def get_all_organizations():
    collection = get_organization_collection()
    data = await collection.find().to_list(length=100)
    organizations = []
    for item in data:
        item["id"] = str(item["_id"])
        organizations.append(OrganizationResponse(**item))
    logger.info(f"Returning all organizations: {len(organizations)} found")
    return organizations
@router.get("/{domain_id}/{email}", response_model=OrganizationResponse)
async def get_organization_by_domain_and_email(domain_id: str, email: str):
    collection = get_organization_collection()
    org = await collection.find_one({"domain_id": domain_id, "email": email})
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    org["id"] = str(org["_id"])
    logger.info(f"Fetched organization data: {org}")
    return OrganizationResponse(**org)
@router.get("/domain-from-email")
async def get_domain_from_email(email: str = Query(...)):
    """
    Critical endpoint used by frontend on OrganizationSetup page load
    to fetch existing trial data using only the email (from verification link)
    """
    if not email:
        raise HTTPException(status_code=400, detail="Email is required")
    trial_coll = trial_collection()
    trial_user = await trial_coll.find_one({"email": email})
    
    if not trial_user:
        raise HTTPException(status_code=404, detail="No trial found for this email")

    # Now check if organization already exists
    org_coll = get_organization_collection()
    existing_org = await org_coll.find_one({"email": email, "domain_id": trial_user["domain_id"]})

    response = {
        "domain_id": trial_user["domain_id"],
        "email": trial_user["email"],
        "firstName": trial_user.get("firstName"),
        "lastName": trial_user.get("lastName"),
        "companyName": trial_user.get("companyName"),
        "mobile": trial_user.get("mobile"),
        "countryCode": trial_user.get("countryCode"),
        "email_verified": trial_user.get("email_verified", False),
        "trial_end": trial_user.get("trial_end"),
        "organization_exists": bool(existing_org),
    }

    if existing_org:
        response["organization"] = {
            "organization_name": existing_org.get("organization_name"),
            "logo_url": existing_org.get("logo_url"),
            # add other fields you want to pre-fill
        }

    return response