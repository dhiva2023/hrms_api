# dashboard/utils.py
import os
import jwt
from config import mongo_client
from tenant.utils import make_tenant_db_name

MASTER_DB = os.getenv("DB_NAME", "test_db")

# ✅ Reads JWT_SECRET_KEY from env — matches what config.py and the login
# system use to SIGN tokens. The old code used "changeme" which caused every
# token verification to fail with InvalidSignatureError.
JWT_SECRET = os.getenv("JWT_SECRET_KEY", "supersecretkey")
ALGORITHM = "HS256"


def decode_token(token: str):
    return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])


def get_tenant_db_from_request(auth_header: str):
    if not auth_header or not auth_header.startswith("Bearer "):
        raise ValueError("Missing or malformed Authorization header")

    token = auth_header.split(" ")[1]

    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError as e:
        raise ValueError(f"Invalid token: {e}")

    domain_id = payload.get("domain_id")
    if not domain_id:
        raise ValueError("domain_id missing from token payload")

    master_db = mongo_client[MASTER_DB]
    org = master_db["organization"].find_one({"domain_id": domain_id})
    if not org:
        raise ValueError(f"Organization not found for domain_id: {domain_id}")

    tenant_db_name = org.get("tenant_db")
    if not tenant_db_name:
        tenant_db_name = make_tenant_db_name(org.get("domain"))

    return payload, mongo_client[tenant_db_name]