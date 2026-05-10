#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\signup\utils.py
import re
import secrets
import string
import traceback
import urllib.parse
import secrets
from datetime import datetime, timedelta
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection
import jwt
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import smtplib
import pycountry
import phonenumbers
from fastapi import HTTPException
from envconfig.settings import get_settings

settings = get_settings()
# ---------- Configuration ----------
MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

JWT_SECRET = settings.JWT_SECRET
JWT_ALGORITHM = settings.JWT_ALGORITHM
JWT_ACCESS_EXPIRE_MIN_MINUTES = settings.JWT_ACCESS_EXPIRE_MIN_MINUTES

FRONTEND_BASE = settings.FRONTEND_BASE_URL
BACKEND_BASE =  settings.BACKEND_BASE_URL

# ---------- Mongo helpers ----------
_client: Optional[AsyncIOMotorClient] = None

def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URI)
    return _client

def get_db() -> AsyncIOMotorDatabase:
    return get_client()[DB_NAME]

def trial_collection() -> AsyncIOMotorCollection:
    """Get the trial_signups collection"""
    return get_db()["trial_signups"]

def otp_collection() -> AsyncIOMotorCollection:
    """Get the otp collection"""
    return get_db()["trial_otps"]

# ---------- Indexes (call once on startup) ----------
async def ensure_indexes():
    db = get_db()
    # Unique index on email
    await db["trial_signups"].create_index("email", unique=True)
    # Index for verification token
    await db["trial_signups"].create_index("verification_token")
    # TTL index for expired verification tokens (48 hours)
    await db["trial_signups"].create_index(
        "verification_token_expires", 
        expireAfterSeconds=48 * 60 * 60
    )
    print("✅ Database indexes ensured")

# ---------- Domain helpers ----------
def extract_domain(email: str) -> Optional[str]:
    if "@" not in email:
        return None
    return email.split("@", 1)[1].lower().strip()

def sanitize_domain(domain: str) -> str:
    clean = re.sub(r"[^0-9a-zA-Z]+", "_", domain.strip().lower())
    return f"tenant__{clean}"

def get_frontend_base_url() -> str:
    return FRONTEND_BASE.rstrip("/")

def get_backend_base_url() -> str:
    return BACKEND_BASE.rstrip("/")

# ---------- Token helpers ----------
def generate_verification_token(length: int = 6) -> str:
    """Generate a 6-digit numeric verification code"""
    return "".join(secrets.choice(string.digits) for _ in range(6))

def create_access_token(data: dict, expires_minutes: int = JWT_ACCESS_EXPIRE_MIN_MINUTES) -> str:
    payload = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=expires_minutes)
    payload.update({"exp": expire, "iat": datetime.utcnow()})
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token

# ---------- Email helper ----------
def send_notification(email: str, subject: str, html: str):
    sender_email = settings.SENDER_EMAIL
    sender_password = settings.SENDER_PASSWORD
    smtp_server = settings.SMTP_SERVER
    smtp_port = settings.SMTP_PORT

    if not sender_email or not sender_password or not smtp_server:
        # Fallback: log to console (useful in dev)
        print("⚠️ SMTP creds missing; printing verification message instead of sending email.")
        print(f"To: {email}")
        print(f"Subject: {subject}")
        print(html)
        return

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = email
    msg["Subject"] = subject
    msg.attach(MIMEText(html, "html"))

    try:
        server = smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=20)
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, email, msg.as_string())
        server.quit()
        print(f"✅ Verification email sent to {email}")
    except Exception as e:
        print("❌ Email sending failed:")
        traceback.print_exc()

def send_verification_email(email: str, name: str, code: str):
    """Send 6-digit verification code via email with auto-fill link"""
    subject = "Your VMASOFT HRMS Verification Code"
    backend_url = get_backend_base_url()
    frontend_url = get_frontend_base_url()
    
    # Create auto-verify link to backend endpoint
    safe_email = urllib.parse.quote(email)
    auto_verify_link = f"{backend_url}/hrmsapi/trial/auto-verify-email?email={safe_email}&code={code}"
    print(f"🔗 Auto-verify link generated: {auto_verify_link}")
    
    # Create verification page link for manual entry
    verify_page_link = f"{frontend_url}/verify-code?email={safe_email}&code={code}"
    
    print(f"📧 Creating verification links for {email}")
    print(f"   Auto-verify link: {auto_verify_link}")
    print(f"   Manual entry link: {verify_page_link}")
    
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 30px; border: 1px solid #e0e0e0; border-radius: 12px; background: #ffffff;">
        <h2 style="color: #1a5fb4; text-align: center;">Welcome {name}! 👋</h2>
        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            Thank you for signing up for your <strong>15-day free VMASOFT HRMS trial</strong>.
        </p>
        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            Your verification code is:
        </p>

        <div style="text-align: center; margin: 40px 0;">
            <div style="font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #1a5fb4; background: #f0f7ff; padding: 20px; border-radius: 12px; display: inline-block;">
                {code[0]} {code[1]} {code[2]} {code[3]} {code[4]} {code[5]}
            </div>
        </div>

        <div style="text-align: center; margin: 30px 0;">
            <a href="{auto_verify_link}" 
               style="background: #1a5fb4; color: white; padding: 16px 40px; text-decoration: none; border-radius: 8px; font-size: 18px; font-weight: bold;">
                Click to Auto-Verify
            </a>
        </div>

        <p style="font-size: 14px; color: #666; text-align: center;">
            Or visit the verification page:<br>
            <a href="{verify_page_link}" style="color: #1a5fb4;">
                {verify_page_link}
            </a>
        </p>

        <div style="margin-top: 30px; padding: 15px; background: #fff3cd; border-radius: 8px;">
            <p style="margin: 0; color: #856404;">
                <strong>Auto-Verify Feature:</strong> Clicking the button will automatically verify your email and redirect you to organization setup.
                This link is personalized for you and expires in 2 hours.
            </p>
        </div>

        <div style="margin-top: 20px; padding: 15px; background: #f0f7ff; border-radius: 8px;">
            <p style="margin: 0; color: #1a5fb4; font-size: 14px;">
                <strong>Manual Entry:</strong> If the auto-verify doesn't work, you can manually enter the code on the verification page: 
                <span style="font-family: monospace; font-weight: bold; font-size: 16px;">{code}</span>
            </p>
        </div>

        <p style="font-size: 12px; color: #999; text-align: center; margin-top: 30px;">
            If you didn't request this signup, please ignore this email.
        </p>
    </div>
    """
    send_notification(email, subject, html)

# ---------- Country codes ----------
def generate_country_codes():
    """Generate all countries with their phone dialing codes."""
    result = []
    seen = set()
    for country in pycountry.countries:
        try:
            code = phonenumbers.country_code_for_region(country.alpha_2)
            if code and (country.alpha_2, code) not in seen:
                result.append({"name": country.name, "code": f"+{code}", "iso_code": country.alpha_2})
                seen.add((country.alpha_2, code))
        except Exception:
            continue
    return sorted(result, key=lambda x: x["name"])

# ---------- Tenant collection helper ----------
async def ensure_tenant_collection(domain: str):
    """
    Ensure tenant-specific collection exists
    """
    try:
        db = get_db()
        tenant_collection_name = sanitize_domain(domain)
        collections = await db.list_collection_names()

        if tenant_collection_name not in collections:
            await db.create_collection(tenant_collection_name)
            print(f"✅ Created tenant collection: {tenant_collection_name}")
        else:
            print(f"ℹ️ Tenant collection already exists: {tenant_collection_name}")
    except Exception as e:
        print(f"❌ Failed to ensure tenant collection: {e}")
        raise

# ---------- Cleanup helper ----------
async def cleanup_expired_verifications():
    """
    Clean up expired verification records (older than 48 hours)
    """
    coll = trial_collection()
    cutoff = datetime.utcnow() - timedelta(hours=48)
    
    result = await coll.delete_many({
        "email_verified": False,
        "created_at": {"$lt": cutoff}
    })
    
    print(f"🔄 Cleaned up {result.deleted_count} expired verification records")
    return result.deleted_count

# Initialize country codes
COUNTRY_CODES = generate_country_codes()

def test_users_collection() -> AsyncIOMotorCollection:
    return get_db()["test_users"]