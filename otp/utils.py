import secrets
from datetime import datetime, timedelta
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorCollection
from fastapi import HTTPException
import logging

from signup.utils import get_db  

logger = logging.getLogger(__name__)

OTP_EXPIRY_MINUTES = 15
OTP_COLLECTION_NAME = "trial_otps"  



def otp_collection() -> AsyncIOMotorCollection:
    """Return the central OTP collection."""
    return get_db()[OTP_COLLECTION_NAME]


def generate_otp() -> str:
    """Generate a 6-character hex OTP."""
    return secrets.token_hex(3).upper()

async def generate_and_store_otp(email: str, domain_id: str) -> str: 
    """Generate and store OTP for trial signup."""
    otp = generate_otp()
    expires_at = datetime.utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)

    coll = otp_collection()
    await coll.update_one(
        {"email": email, "domain_id": domain_id},
        {"$set": {
            "otp": otp,
            "expires_at": expires_at,
            "used": False,
            "created_at": datetime.utcnow()
        }},
        upsert=True
    )
    logger.info(f"OTP stored for {email} (domain_id={domain_id}) until {expires_at}")
    return otp



async def verify_otp(email: str, domain_id: str, otp: str) -> bool: 
    """
    Verify OTP for a trial signup.
    Returns True if valid, False otherwise.
    """
    coll = otp_collection()
    record = await coll.find_one({"email": email, "domain_id": domain_id})

    if not record:
        logger.warning(f"No OTP record for {email}")
        return False

    if record.get("used", False):
        logger.warning(f"OTP already used for {email}")
        return False

    if record.get("otp") != otp:
        logger.warning(f"OTP mismatch for {email}")
        return False

    if datetime.utcnow() > record.get("expires_at", datetime.utcnow()):
        logger.warning(f"OTP expired for {email}")
        await coll.delete_one({"email": email, "domain_id": domain_id})
        return False


    await coll.update_one({"email": email, "domain_id": domain_id}, {"$set": {"used": True}})
    await coll.delete_one({"email": email, "domain_id": domain_id})
    logger.info(f"OTP verified and removed for {email}")
    return True



async def resend_otp(email: str, domain_id: str) -> str: 
    """Resend OTP for trial signup."""
    return await generate_and_store_otp(email, domain_id)


async def cleanup_expired_otps():
    """Remove expired OTPs."""
    coll = otp_collection()
    result = await coll.delete_many({"expires_at": {"$lt": datetime.utcnow()}})
    logger.info(f"Cleaned {result.deleted_count} expired OTPs")
    
def test_users_collection() -> AsyncIOMotorCollection:
    return get_db()["test_users"]