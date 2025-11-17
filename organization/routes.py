import os
import uuid
import random
import string
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form, Query, requests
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
OTP_EXPIRY_MINUTES = 10
def generate_otp() -> str:
    return "".join(random.choices(string.digits, k=4))
async def send_sms(phone: str, otp: str) -> bool:
    message = (
        f"Dear User, use this OTP {otp} to install the Bestmummy YenERP APP, "
        f"do not share this code with Anyone - Valid for 10 mins."
    )
    encoded_message = urllib.parse.quote(message)

    url = (
        f"https://mailcon.in/vb/apikey.php"
        f"?apikey=w31prN4CCtJg7XvK"
        f"&senderid=BMUMMY"
        f"&templateid=1707171032032584299"
        f"&number={phone}"
        f"&message=Dear User, use this OTP {otp} to install the Bestmummy YenERP APP, "
        f"do not share this code with Anyone - This OTP will be valid for the next 10 mins."
    )

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.get(url)
            print("SMS Response:", resp.text)
            return resp.status_code == 200 and "success" in resp.text.lower()
        except Exception as e:
            print("SMS Error:", e)
            return False


def otp_collection() -> Collection:
    return trial_collection()
async def get_domain_id_by_email(email: str) -> str:
    coll = trial_collection()
    user = await coll.find_one({"email": email}, {"domain_id": 1})
    if not user or not user.get("domain_id"):
        raise HTTPException(status_code=404, detail="Email not registered for trial")
    return user["domain_id"]


async def get_organization_by_subdomain(subdomain: str):
    org = await get_organization_collection.find_one({"subdomain": subdomain})
    return org
@router.post("/send-otp")
async def send_otp(phone: str = Query(...)):
    coll = otp_collection()

    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    sms_status = await send_sms(phone, otp)
    if not sms_status:
        raise HTTPException(status_code=500, detail="Failed to send OTP")

    existing = await coll.find_one({"phone": phone})

    if existing:
        # update existing OTP
        await coll.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "otp": otp,
                    "expires_at": expires,
                    "verified": False,
                    "updated_at": now
                }
            }
        )
    else:
        await coll.insert_one({
            "phone": phone,
            "otp": otp,
            "expires_at": expires,
            "verified": False,
            "created_at": now,
            "updated_at": now
        })

    return {"status": "OTP sent successfully", "expires_in": OTP_EXPIRY_MINUTES}


# ---------------------------
# RESEND OTP
# ---------------------------
@router.post("/resend-otp")
async def resend_otp(phone: str = Query(...)):
    coll = otp_collection()

    existing = await coll.find_one({"phone": phone})
    if not existing:
        raise HTTPException(status_code=404, detail="No OTP found. Please request a new OTP.")

    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    sms_status = await send_sms(phone, otp)
    if not sms_status:
        raise HTTPException(status_code=500, detail="Failed to resend OTP")

    await coll.update_one(
        {"_id": existing["_id"]},
        {
            "$set": {
                "otp": otp,
                "expires_at": expires,
                "verified": False,
                "updated_at": now
            }
        }
    )

    return {"status": "OTP resent successfully", "expires_in": OTP_EXPIRY_MINUTES}


# ---------------------------
# VERIFY OTP
# ---------------------------
@router.post("/verify-otp")
async def verify_otp(
    phone: str = Query(...),
    otp: str = Query(...)
):
    coll = otp_collection()

    record = await coll.find_one({"phone": phone})
    if not record:
        raise HTTPException(status_code=404, detail="OTP not found")

    if record.get("verified"):
        return {"status": "Already verified"}

    if datetime.utcnow() > record["expires_at"]:
        raise HTTPException(status_code=400, detail="OTP expired")

    if record["otp"] != otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    await coll.update_one(
        {"_id": record["_id"]},
        {"$set": {"verified": True}}
    )

    return {"status": "OTP verified successfully"}

@router.get("/domain-from-email")
async def get_domain_from_email(email: str = Query(...)):
    domain_id = await get_domain_id_by_email(email)
    return {"domain_id": domain_id}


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