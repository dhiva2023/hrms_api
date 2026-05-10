# dashboard/utils.py
import os
from fastapi import Depends, Request
import jwt
from motor.motor_asyncio import AsyncIOMotorClient
from config import mongo_client
from tenant.utils import make_tenant_db_name
from envconfig.settings import get_settings

settings = get_settings()

MASTER_DB = "test_db"

# ✅ Reads JWT_SECRET_KEY from env — matches what config.py and the login
# system use to SIGN tokens. The old code used "changeme" which caused every
# token verification to fail with InvalidSignatureError.
JWT_SECRET = settings.JWT_SECRET
ALGORITHM = "HS256"
MONGO_URI = settings.MONGO_URI
_mongo_client = AsyncIOMotorClient(MONGO_URI)


def decode_token(token: str):
    return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

async def get_tenant_db_from_request(auth_header: str):
    if not auth_header or not auth_header.startswith("Bearer "):
        raise ValueError("Missing or malformed Authorization header")
    
    token = auth_header.split(" ")[1]
    master_db = _mongo_client["test_db"]
    payload = decode_token(token)
    email = payload.get("sub")
    domain_id = payload.get("domain_id")
    if not domain_id:
        raise ValueError("domain_id missing")
    # users = await master_db["test_users"].find_one({"user_email": email})
    # if not users:
    #     raise ValueError("user not found")

    return domain_id, email