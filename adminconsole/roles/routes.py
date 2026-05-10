# C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\adminconsole\roles\routes.py
from fastapi import APIRouter, HTTPException, Query, Depends, Request
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import IndexModel, ASCENDING
import os
from fastapi import APIRouter, FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from .models import OrgRole, RoleList
from typing import List
from datetime import datetime, timezone
from jose import jwt, JWTError
from fastapi import Header, HTTPException
from envconfig.settings import get_settings

settings = get_settings()

SECRET_KEY = settings.JWT_SECRET
ALGORITHM = settings.JWT_ALGORITHM

MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)


async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

async def create_indexes(
    db=Depends(get_tenant_db)
):
    """Call this on app startup to ensure unique index on role id per org."""
    roles_collection = db["org_roles"]
    await roles_collection.create_index(
        [("id", ASCENDING)],
        unique=True,
        name="unique_role_id"
    )

@router.post("/create-roles")
async def create_roles(
    data: OrgRole,
    authorization: str = Header(None),
    db=Depends(get_tenant_db)
):
    # ───────── Step 1: Decode Token ─────────
    email = get_email_from_token(authorization)

    # ───────── Step 2: Extract Domain ─────────
    domain = extract_domain(email)

    # ───────── Step 3: Get Tenant Roles Collection ─────────
    roles_collection = db["roles"]

    # ───────── Step 4: Check Existing Role ─────────
    existing = await roles_collection.find_one({"id": data.id})
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Role with id '{data.id}' already exists."
        )

    # ───────── Step 5: Insert Role ─────────
    await roles_collection.insert_one(data.model_dump())

    return {
        "message": f"Role '{data.name}' created successfully in {domain}",
        "tenant_db": get_tenant_db_name(domain)
    }

def extract_domain(email: str):
    return email.split("@")[1]


def get_tenant_db_name(domain: str):
    return f"tenant__{domain.replace('.', '_')}"


def get_roles_collection_by_domain(domain: str, db=Depends(get_tenant_db)):
    db_name = get_tenant_db_name(domain)
    db = client[db_name]
    return db["roles"]

def get_email_from_token(authorization: str) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = authorization.split(" ")[1]  # Bearer <token>
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        email = payload.get("sub")  # usually stored in 'sub'
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        return email

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

@router.put("/roles/{role_id}")
async def update_role(
    role_id: str,
    role: OrgRole,
    authorization: str = Header(None)
):
    # 🔐 token decode
    email = get_email_from_token(authorization)

    # 🌐 domain extract
    domain = extract_domain(email)

    # 📦 tenant DB
    roles_collection = get_roles_collection_by_domain(domain)

    # 🔄 update
    result = await roles_collection.replace_one(
        {"id": role_id},
        role.model_dump()
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Role not found.")

    return {"message": "Role updated successfully"}

@router.get("/fetch-roles", response_model=List[OrgRole])
async def list_roles(authorization: str = Header(None)):

    # 🔐 token decode
    email = get_email_from_token(authorization)

    # 🌐 domain extract
    domain = extract_domain(email)

    # 📦 correct tenant collection
    roles_collection = get_roles_collection_by_domain(domain)

    # 📥 fetch roles
    roles = await roles_collection.find({}, {"_id": 0}).to_list(length=100)

    return roles

@router.get("/roles/{role_id}", response_model=OrgRole)
async def get_role(role_id: str, authorization: str = Header(None)):

    email = get_email_from_token(authorization)
    domain = extract_domain(email)
    roles_collection = get_roles_collection_by_domain(domain)

    role = await roles_collection.find_one({"id": role_id}, {"_id": 0})

    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")

    return role

@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(role_id: str, authorization: str = Header(None)):

    email = get_email_from_token(authorization)
    domain = extract_domain(email)
    roles_collection = get_roles_collection_by_domain(domain)

    result = await roles_collection.delete_one({"id": role_id})

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Role not found.")