import os
import re
from datetime import datetime
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection
import pycountry
import phonenumbers
from fastapi import HTTPException
from datetime import datetime, timedelta
import jwt
from config import Config
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
MONGO_URI =  os.getenv(
    "MONGO_URI",
    "mongodb://admin:YenE580nOOUE6cDhQERP@194.233.78.90:27017/admin"
    "?appName=mongosh+2.1.1&authSource=admin&authMechanism=SCRAM-SHA-256"
    "&replicaSet=yenerp-cluster"
)
DB_NAME = "hrms_db"

_client: Optional[AsyncIOMotorClient] = None


def get_client() -> AsyncIOMotorClient:
    """Singleton MongoDB client."""
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URI)
    return _client


def get_db() -> AsyncIOMotorDatabase:
    """Return active MongoDB database."""
    return get_client()[DB_NAME]


def trial_collection() -> AsyncIOMotorCollection:
    """Collection for trial signups."""
    return get_db()["trial_signups"]


def send_notification(email: str, subject: str, html: str):
    sender_email = os.getenv("SENDER_EMAIL")
    sender_password = os.getenv("SENDER_PASSWORD")
    smtp_server = os.getenv("SMTP_SERVER")
    smtp_port = int(os.getenv("SMTP_PORT"))

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = email
    msg["Subject"] = subject

    msg.attach(MIMEText(html, "html"))

    try:
        server = smtplib.SMTP_SSL(smtp_server, smtp_port)
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, email, msg.as_string())
        server.quit()
        print("✅ Verification email sent!")
    except Exception as e:
        print("❌ Email sending failed:", str(e))

def extract_domain(email: str) -> Optional[str]:
    """Extract domain from email address."""
    if "@" not in email:
        return None
    return email.split("@")[1].lower()

def generate_country_codes():
    """Generate all countries with their phone dialing codes."""
    result = []
    seen = set()
    for country in pycountry.countries:
        try:
            code = phonenumbers.country_code_for_region(country.alpha_2)
            if code and (country.alpha_2, code) not in seen:
                result.append({"name": country.name, "code": f"+{code}"})
                seen.add((country.alpha_2, code))
        except Exception:
            continue
    return sorted(result, key=lambda x: x["name"])


# -------------------- TENANT HELPERS --------------------

def sanitize_domain(domain: str) -> str:
    """
    Convert a domain to a tenant-safe collection name.
    Example: 'acme.co.in' -> 'tenant__acme_co_in'
    """
    clean = re.sub(r'[^0-9a-zA-Z]+', '_', domain.strip().lower())
    return f"tenant__{clean}"

async def get_tenant_collection(domain_id: str, base_collection: str) -> AsyncIOMotorCollection:
    if not domain_id:
        raise HTTPException(status_code=400, detail="Missing domain_id")
    safe_domain = domain_id.replace(".", "_").replace("-", "_")
    collection_name = f"{base_collection}_{safe_domain}"
    return get_db()[collection_name]

async def resolve_tenant_from_email(email: str) -> str:
    """
    Resolve tenant domain name based on user's email.
    Example: user@acme.com → tenant__acme_com
    """
    domain = extract_domain(email)
    if not domain:
        raise HTTPException(status_code=400, detail="Invalid email address.")
    return sanitize_domain(domain)


async def ensure_tenant_collection(domain: str):
    """
    Ensure tenant collection exists for given domain.
    Example: tenant__acme_com
    """
    db = get_db()
    coll_name = sanitize_domain(domain)
    collections = await db.list_collection_names()

    if coll_name not in collections:
        await db.create_collection(coll_name)
        print(f"✅ Created tenant collection: {coll_name}")
    else:
        print(f"ℹ️ Tenant collection already exists: {coll_name}")


def get_tenant_collection_by_domain(domain: str) -> AsyncIOMotorCollection:
    """
    Get a tenant's main user collection.
    Example: tenant__acme_com
    """
    db = get_db()
    coll_name = sanitize_domain(domain)
    return db[coll_name]

def create_access_token(data: dict) -> str:
    """Generate JWT access token with expiry."""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=Config.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    token = jwt.encode(to_encode, Config.JWT_SECRET_KEY, algorithm=Config.JWT_ALGORITHM)
    return token