# policy/routes.py
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query
from datetime import datetime
from typing import Optional
import json
import logging

from signup.utils import trial_collection

from .models import PolicyBase, PolicyResponse
from .utils import get_policy_collection  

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

@router.post("/save", response_model=PolicyResponse)
async def save_policy(
    domain_id: str = Form(...),
    email: str = Form(...),
    policy_data: str = Form(...),
):
    if not policy_data or not policy_data.strip():
        raise HTTPException(status_code=400, detail="policy_data is required")

    try:
        policy_dict = json.loads(policy_data)
        if not isinstance(policy_dict, dict):
            raise ValueError("policy_data must be a JSON object")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    if "policy_name" not in policy_dict:
        raise HTTPException(status_code=400, detail="policy_name is required")

    collection = get_policy_collection()

    existing = await collection.find_one({"$or": [{"domain_id": domain_id}, {"email": email}]})

    now = datetime.utcnow()
    policy_data = {
        **policy_dict,
        "domain_id": domain_id,
        "email": email,
        "updated_at": now
    }

    if existing:
        await collection.update_one({"_id": existing["_id"]}, {"$set": policy_data})
        policy_data["id"] = str(existing["_id"])
        policy_data["created_at"] = existing.get("created_at", now)
    else:
        policy_data["created_at"] = now
        result = await collection.insert_one(policy_data)
        policy_data["id"] = str(result.inserted_id)

    return policy_data

@router.patch("/{domain_id}/{email}", response_model=PolicyBase)
async def patch_policy(domain_id: str, email: str, payload: PolicyResponse):
    collection = get_policy_collection ()
    existing = await collection.find_one({"email": email, "domain_id": domain_id})

    if not existing:
        raise HTTPException(status_code=404, detail="policy not found")

    update_data = {k: v for k, v in payload.dict().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()

    await collection.update_one({"_id": existing["_id"]}, {"$set": update_data})

    updated = await collection.find_one({"_id": existing["_id"]})
    updated["id"] = str(updated["_id"])
    return updated


@router.get("/", response_model=list[PolicyBase])
async def get_all_policys():
    collection = get_policy_collection ()
    data = await collection.find().to_list(length=100)

    for item in data:
        item["id"] = str(item["_id"])

    return data


@router.get("/{domain_id}/{email}", response_model=PolicyBase)
async def get_policy_by_domain_and_email(domain_id: str, email: str):
    collection = get_policy_collection()
    policy = await collection.find_one({"domain_id": domain_id, "email": email})
    if not policy:
        raise HTTPException(status_code=404, detail="policy not found")
    policy["id"] = str(policy["_id"])
    return policy
