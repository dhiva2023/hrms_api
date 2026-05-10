#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\signup\routes.py
import random
import re
import urllib.parse
from pymongo import ReturnDocument
import string
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, HTTPException, Form, Query, Request, BackgroundTasks
from fastapi.responses import RedirectResponse
import httpx
from bson import ObjectId
import jwt
from pydantic import EmailStr
from otp.utils import generate_otp, otp_collection
from .models import SignupModel, TrialResponse, VerificationResponse
from signup.utils import (
    BACKEND_BASE,
    FRONTEND_BASE,
    send_notification,
    trial_collection,
    extract_domain,
    send_verification_email,
    create_access_token,
    get_frontend_base_url,
    generate_verification_token,
    cleanup_expired_verifications,
    COUNTRY_CODES
)
from .cleanup import (
    cleanup_unverified_signups,
    get_cleanup_stats,
    create_test_signup,
    run_test_cleanup_cycle,
    EXPIRY_MINUTES,
    SCHEDULE_MINUTES
)
from signup.utils import trial_collection, test_users_collection
from invite_employee import models
from envconfig.settings import get_settings
from motor.motor_asyncio import AsyncIOMotorClient
from fastapi import APIRouter, Depends
from globalmodels import APIResponse, UserModel

settings = get_settings()
router = APIRouter()

MONGO_URI = settings.MONGO_URI
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "protonmail.com"}
OTP_EXPIRY_MINUTES = 10
VERIFICATION_TOKEN_EXPIRY_MINUTES = 120  # 2 hours

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

def generate_otp() -> str:
    return "".join(random.choices(string.digits, k=4))


async def _send_sms(phone: str, otp: str) -> bool:
    url = (
        f"https://sms.mailcon.in/vb/apikey.php"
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

def make_tenant_db_name(domain: str) -> str:
    domain = domain.lower().strip()
    domain = re.sub(r"[^a-z0-9]", "_", domain)
    domain = re.sub(r"_+", "_", domain)
    domain = domain.strip("_")
   
    return f"tenant__{domain}"

def send_verification_email(email: str, name: str, code: str):
    subject = "Your VMASOFT HRMS Verification Code"
    frontend_url = get_frontend_base_url()

    safe_email = urllib.parse.quote_plus(email)
    safe_code = urllib.parse.quote_plus(code)

    auto_verify_link = f"{frontend_url}/verify-code?email={safe_email}&code={safe_code}&auto=true"
    manual_link = f"{frontend_url}/verify-code?email={safe_email}&code={safe_code}"

    print(f"📧 Email links for {email}:")
    print(f" Auto-verify: {auto_verify_link}")
    print(f" Manual: {manual_link}")

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 30px; border: 1px solid #e0e0e0; border-radius: 12px; background: #ffffff;">
        <h2 style="color: #1a5fb4; text-align: center;">Welcome {name}! 👋</h2>
        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            Thank you for signing up for your <strong>15-day free VMASOFT HRMS trial</strong>.
        </p>
        <div style="text-align: center; margin: 40px 0;">
            <div style="font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #1a5fb4; background: #f0f7ff; padding: 20px; border-radius: 12px; display: inline-block;">
                {code[0]} {code[1]} {code[2]} {code[3]} {code[4]} {code[5]}
            </div>
        </div>
        <p style="text-align: center; margin: 30px 0;">
            <a href="{auto_verify_link}" target="_blank" rel="noopener noreferrer"
               style="display: inline-block; background: #1976d2; color: white !important; font-size: 18px; font-weight: bold; padding: 16px 40px; border-radius: 8px; text-decoration: none; box-shadow: 0 4px 15px rgba(25, 118, 210, 0.4); margin: 30px 0;">
              Verify &amp; Continue
            </a>
        </p>
        <div style="margin-top: 30px; padding: 15px; background: #d4edda; border-radius: 8px; text-align: center;">
            <p style="margin: 0; color: #155724;">
                <strong>⚠️ One-Click Verification:</strong><br>
                Click the button above to verify your email automatically.<br>
                This link can only be used once and expires in 2 hours.
            </p>
        </div>
        <div style="margin-top: 20px; padding: 15px; background: #f0f7ff; border-radius: 8px;">
            <p style="margin: 0; color: #1a5fb4; font-size: 14px;">
                <strong>Alternative Method:</strong><br>
                If the button doesn't work, click here for manual code entry:
                <a href="{manual_link}" style="color: #1a5fb4; text-decoration: underline;">{manual_link}</a>
            </p>
        </div>
        <p style="font-size: 12px; color: #999; text-align: center; margin-top: 40px;">
            If you didn't request this signup, please ignore this email.<br>
            This verification code will expire in 2 hours.
        </p>
    </div>
    """
    send_notification(email, subject, html)


def get_frontend_base_url() -> str:
    base = FRONTEND_BASE.rstrip("/")
    print(f"🌐 Frontend URL: {base}")
    return base


def get_backend_base_url() -> str:
    base = BACKEND_BASE.rstrip("/")
    print(f"🔧 Backend URL: {base}")
    return base


async def generate_employee_id(db):
    counter = await db["counters"].find_one_and_update(
        {"_id": "employee_id"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER
    )

    seq = counter["seq"]
    return f"IND-{seq:03d}"

@router.post("/signup", response_model=TrialResponse)
async def create_trial_signup(
    firstName: str = Form(...),
    lastName: str = Form(...),
    companyName: str = Form(...),
    email: EmailStr = Form(...),
    countryCode: str = Form(...),
    mobile: str = Form(...),
    industryType: Optional[str] = Form(None),
    designation: Optional[str] = Form(None),
    agreeTerms: bool = Form(...),
):
    try:
        print(f"🔔 Starting signup process for: {email}")

        if designation and not re.match(r"^[a-zA-Z0-9\s&()-]{1,100}$", designation):
            raise HTTPException(status_code=400, detail="Invalid designation format")

        base_domain = extract_domain(email)
        if not base_domain:
            raise HTTPException(status_code=400, detail="Invalid email format")

        if base_domain.lower() in {d.lower() for d in FREE_EMAIL_DOMAINS}:
            raise HTTPException(status_code=400, detail="Free email domains are not allowed. Please use a corporate email.")

        coll = trial_collection()
        tenant_db = _mongo_client[make_tenant_db_name(base_domain)]
        employeeColl = tenant_db['employees']

        existing_user = await coll.find_one({"email": email})
        existing_emp = await employeeColl.find_one({"official_email": email})

        if existing_user:
            if existing_user.get("email_verified", False):
                raise HTTPException(status_code=400, detail="This email is already registered and verified. Please sign in.")
            else:
                raise HTTPException(status_code=400, detail="A verification email was already sent to this address. Please check your inbox/spam.")
            
        if existing_emp:
            if existing_emp.get("email_verified", False):
                raise HTTPException(status_code=400, detail="This email is already registered and verified in the tenant database. Please sign in.")
            else:
                raise HTTPException(status_code=400, detail="A verification email was already sent to this address in the tenant database. Please check your inbox/spam.")

        existing_by_domain = await coll.find_one({"domain": base_domain})
        if existing_by_domain:
            raise HTTPException(status_code=409, detail="An organization with this domain already exists.")

        domain_id = str(ObjectId())
        trial_start = datetime.utcnow()
        trial_end = trial_start + timedelta(days=15)
        verification_token = generate_verification_token()
        token_expires = datetime.utcnow() + timedelta(minutes=VERIFICATION_TOKEN_EXPIRY_MINUTES)

        user_model = UserModel()
        employee_id = await generate_employee_id(tenant_db)

        signup_data = {
            "firstName": firstName,
            "lastName": lastName,
            "companyName": companyName,
            "email": email,
            "mobile": mobile,
            "countryCode": countryCode,
            "agreeTerms": agreeTerms,
            "industryType": industryType,
            "designation": designation,
            "domain": base_domain,
            "domain_id": domain_id,
            "trial_start": trial_start,
            "trial_end": trial_end,
            "verification_token": verification_token,
            "verification_token_expires": token_expires,
            "email_verified": False,
            "verification_message_shown": False,
            "status": "pending",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }

        admin_data = {
            "employee_id": employee_id,
            "first_name": firstName,
            "last_name": lastName,
            "domain_id": domain_id,
            "official_email": email,
            "email_verified": False,
            "role": designation.lower()
        }
        admin = UserModel(**admin_data)
        admin_dict = admin.model_dump()

        # adminUser = user_model.model_copy(update=admin_dict)
        # adminUser_dict = adminUser.model_dump()
        # print("user: ", adminUser_dict)

        result = await coll.insert_one(signup_data)
        print(f"✅ Signup data stored with ID: {result.inserted_id}")

        tenant_result = await employeeColl.insert_one(admin_dict)
        print(f"✅ Signup admin data stored with ID: {tenant_result.inserted_id}")

        stored_data = await coll.find_one({"_id": result.inserted_id})
        if stored_data:
            print(f"✅ Data verification: Token = {stored_data.get('verification_token')}")
            print(f"✅ Data verification: Expires = {stored_data.get('verification_token_expires')}")

        print(f"📧 Sending verification email to: {email}")
        send_verification_email(email, firstName, verification_token)

        return TrialResponse(
            id=domain_id,
            trial_start=trial_start,
            trial_end=trial_end,
            domain_id=domain_id,
            message=f"Welcome {firstName}! Please check your email for the 6-digit verification code.",
            verification_token=verification_token
        )

    except Exception as e:
        print(f"❌ Error during signup: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error during signup")


@router.get("/verify-email")
async def verify_email_get(
    request: Request,
    email: str = Query(...),
    token: Optional[str] = Query(None)
):
    try:
        print(f"🔍 Email verification link clicked for: {email}")
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote(email)
        coll = trial_collection()
        user = await coll.find_one({"email": email})

        tenant_db_name = make_tenant_db_name(extract_domain(email))
        tenant_db = _mongo_client[tenant_db_name]
        employee_coll = tenant_db["employees"]

        await employee_coll.update_one(
            {"official_email": email},
            {"$set": {"email_verified": True}}
        )

        if not user:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={safe_email}&error=not_found")

        if user.get("email_verified", False):
            return RedirectResponse(url=f"{frontend_url}/login?email={safe_email}&message=already_verified")

        user_status = user.get("status", "").lower()
        if user_status != "pending":
            status_messages = {
                "verified": "already_verified",
                "expired": "verification_expired",
                "rejected": "verification_rejected",
                "approved": "already_approved",
                "suspended": "account_suspended"
            }
            message = status_messages.get(user_status, f"invalid_status_{user_status}")
            return RedirectResponse(url=f"{frontend_url}/login?email={safe_email}&message={message}")

        verification_code = user.get("verification_token")
        if not verification_code or len(verification_code) != 6:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={safe_email}&error=invalid_code")

        token_expires = user.get("verification_token_expires")
        if token_expires and datetime.utcnow() > token_expires:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={safe_email}&error=expired")

        redirect_url = f"{frontend_url}/verify-code?email={safe_email}&code={verification_code}"
        return RedirectResponse(url=redirect_url)

    except Exception as e:
        print(f"❌ Redirect error: {str(e)}")
        frontend_url = get_frontend_base_url()
        return RedirectResponse(url=f"{frontend_url}/verify-code?error=server_error")


# ✅ FIXED: verify-email-code - single clean function, NO duplicate
@router.post("/verify-email-code", response_model=VerificationResponse)
async def verify_email_with_code(
    request: Request,
    email: EmailStr = Form(...),
    verification_code: str = Form(...)
):
    try:
        tenant_db_name = make_tenant_db_name(extract_domain(email))
        tenant_db = _mongo_client[tenant_db_name]
        employee_coll = tenant_db["employees"]

        await employee_coll.update_one(
            {"official_email": email},
            {"$set": {"email_verified": True}}
        )

        print(f"🔐 Verifying email: {email} with code: ***{verification_code[-2:]}")

        if not re.match(r"^\d{6}$", verification_code):
            raise HTTPException(status_code=400, detail="Verification code must be exactly 6 digits")

        coll = trial_collection()
        user = await coll.find_one({"email": email})

        if not user:
            raise HTTPException(status_code=404, detail="No account found with this email")

        if user.get("email_verified", False):
            access_token = create_access_token({
                "user_id": str(user["_id"]),
                "email": email,
                "domain_id": user.get("domain_id")
            })
            return VerificationResponse(
                status="success",
                message="Email already verified",
                email=email,
                domain_id=user.get("domain_id"),
                access_token=access_token,
                email_verified=True
            )

        if user.get("status", "").lower() != "pending":
            raise HTTPException(
                status_code=400,
                detail=f"Verification not allowed. Current status: {user.get('status')}. Please contact support."
            )
        
        if user.get("verification_token") != verification_code:
            raise HTTPException(status_code=400, detail="Invalid verification code. Please check and try again.")

        token_expires = user.get("verification_token_expires")
        if token_expires and datetime.utcnow() > token_expires:
            raise HTTPException(status_code=410, detail="This verification code has expired. Please request a new code.")

        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "email_verified": True,
                "status": "verified",
                "verified_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "verification_token": None,
                "verification_token_expires": None
            }}
        )

        if update_result.modified_count == 0:
            raise HTTPException(status_code=500, detail="Failed to verify email. Please try again.")

        access_token = create_access_token({
            "user_id": str(user["_id"]),
            "sub": email,
            "domain_id": user.get("domain_id"),
            "tenant": make_tenant_db_name(extract_domain(email))
        })

        print(f"🎉 EMAIL VERIFIED for: {email}")
        request.state.tenant = make_tenant_db_name(extract_domain(email))

        return VerificationResponse(
            status="success",
            message="Email verified successfully",
            email=email,
            domain_id=user.get("domain_id"),
            access_token=access_token,
            email_verified=True
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error verifying email: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ✅ FIXED: verify-email POST - single clean function, NO duplicate
@router.post("/verify-email", response_model=VerificationResponse)
async def verify_email_post(
    request: Request,
    email: str = Form(...),
    token: str = Form(None)
):
    try:
        print(f"🔍 POST Verification - Email: {email}")

        verification_token = token or request.headers.get("X-Verification-Token")
        if not verification_token:
            raise HTTPException(status_code=401, detail="Verification token required")

        coll = trial_collection()
        user = await coll.find_one({"email": email, "verification_token": verification_token})

        if not user:
            raise HTTPException(status_code=404, detail="Invalid verification token")

        if user.get("email_verified", False):
            access_token = create_access_token({
                "user_id": str(user["_id"]),
                "email": email,
                "domain_id": user.get("domain_id")
            })
            return VerificationResponse(
                status="success",
                message="Email already verified",
                email=email,
                domain_id=user.get("domain_id"),
                access_token=access_token,
                email_verified=True
            )

        if user.get("status", "").lower() != "pending":
            raise HTTPException(
                status_code=400,
                detail=f"Verification not allowed. Current status: {user.get('status')}"
            )

        if datetime.utcnow() > user["verification_token_expires"]:
            raise HTTPException(status_code=410, detail="Verification token expired")

        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "email_verified": True,
                "status": "verified",
                "verified_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "verification_token": None,
                "verification_token_expires": None
            }}
        )

        if update_result.modified_count == 0:
            raise HTTPException(status_code=500, detail="Failed to verify email")

        access_token = create_access_token({
            "user_id": str(user["_id"]),
            "email": email,
            "domain_id": user.get("domain_id")
        })

        print(f"🎉 EMAIL VERIFIED for: {email}")

        return VerificationResponse(
            status="success",
            message="Email verified successfully",
            email=email,
            domain_id=user.get("domain_id"),
            access_token=access_token,
            email_verified=True
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error verifying email: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/auto-verify-email")
async def auto_verify_email(
    email: str = Query(...),
    code: str = Query(...)
):
    try:
        email = urllib.parse.unquote_plus(email)
        code = urllib.parse.unquote_plus(code)
        print(f"🔍 Auto-verify request - Email: {email}, Code: {code}")

        frontend_url = get_frontend_base_url()

        if not email or not code:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=invalid_request")

        if len(code) != 6 or not code.isdigit():
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=invalid_code")

        coll = trial_collection()
        user = await coll.find_one({"email": email})

        if not user:
            return RedirectResponse(url=f"{frontend_url}/signup?error=user_not_found")

        if user.get("email_verified", False):
            safe_email = urllib.parse.quote_plus(email)
            return RedirectResponse(url=f"{frontend_url}/login?email={safe_email}&message=already_verified")

        user_status = user.get("status", "").lower()
        if user_status != "pending":
            safe_email = urllib.parse.quote_plus(email)
            status_messages = {
                "verified": "already_verified",
                "expired": "verification_expired",
                "rejected": "verification_rejected",
                "approved": "already_approved",
                "suspended": "account_suspended"
            }
            message = status_messages.get(user_status, f"invalid_status_{user_status}")
            return RedirectResponse(url=f"{frontend_url}/login?email={safe_email}&message={message}")

        stored_code = user.get("verification_token")
        if stored_code != code:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=invalid_code")

        token_expires = user.get("verification_token_expires")
        if not token_expires or datetime.utcnow() > token_expires:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=expired")

     
        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "email_verified": True,
                "status": "verified",
                "verified_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "verification_token": None,
                "verification_token_expires": None
            }}
        )

        if update_result.modified_count == 0:
            return RedirectResponse(url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=verification_failed")

        print(f"✅ SUCCESS: Email verified for {email} - Status: pending → verified")

        access_token = create_access_token({
            "user_id": str(user["_id"]),
            "email": email,
            "domain_id": user.get("domain_id")
        })

        safe_email = urllib.parse.quote_plus(email)
        redirect_url = f"{frontend_url}/OrganizationSetup?email={safe_email}&verified=true&token={access_token}"
        print(f"🔀 Redirecting to Organization Setup: {redirect_url}")
        return RedirectResponse(url=redirect_url)

    except Exception as e:
        print(f"❌ Unexpected error in auto-verify: {str(e)}")
        import traceback
        traceback.print_exc()
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote_plus(email) if email else ""
        return RedirectResponse(url=f"{frontend_url}/verify-code?email={safe_email}&error=server_error")


@router.post("/resend-verification-code")
async def resend_verification_code(email: str = Form(...)):
    try:
        print(f"📧 Resend verification code requested for: {email}")
        coll = trial_collection()
        user = await coll.find_one({"email": email, "email_verified": False})

        if not user:
            verified_user = await coll.find_one({"email": email, "email_verified": True})
            if verified_user:
                raise HTTPException(status_code=400, detail="Email is already verified. Please proceed to login.")
            else:
                raise HTTPException(status_code=404, detail="No pending verification found for this email")

        if user.get("status", "").lower() != "pending":
            raise HTTPException(status_code=400, detail=f"Cannot resend verification code. Current status: {user.get('status')}")

        new_code = generate_verification_token()
        new_expires = datetime.utcnow() + timedelta(minutes=120)

        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "verification_token": new_code,
                "verification_token_expires": new_expires,
                "updated_at": datetime.utcnow(),
                "status": "pending"
            }}
        )

        if update_result.modified_count == 0:
            raise HTTPException(status_code=500, detail="Failed to generate new verification code")

        first_name = user.get("firstName", "User")
        send_verification_email(email, first_name, new_code)

        print(f"✅ New verification code sent to: {email}")
        return {"status": "success", "message": "New verification code sent! Please check your email."}

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error resending verification code: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to resend verification code")


@router.post("/check-verification-status")
async def check_verification_status(email: str = Form(...)):
    try:
        coll = trial_collection()
        user = await coll.find_one({"email": email})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        is_verified = user.get("email_verified", False)
        return {
            "email": user["email"],
            "email_verified": is_verified,
            "status": user.get("status", "unknown"),
            "verified_at": user.get("verified_at"),
            "domain_id": user.get("domain_id") if is_verified else None
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error checking verification status: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to check verification status")
    
def make_tenant_db_name(domain: str) -> str:
    domain = domain.lower().strip()
    domain = re.sub(r"[^a-z0-9]", "_", domain)
    domain = re.sub(r"_+", "_", domain)
    domain = domain.strip("_")
   
    return f"tenant__{domain}"

def extract_domain(email: str) -> Optional[str]:
    if "@" not in email:
        return None
    return email.split("@", 1)[1].lower().strip()

@router.get("/check-verification-needed")
async def check_verification_needed(request: Request, email: str = Query(...)):
    coll = trial_collection()
    user = await coll.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    is_verified = user.get("email_verified", False)
    user_status = user.get("status", "").lower()
    return {
        "email": user["email"],
        "email_verified": is_verified,
        "needs_verification": not is_verified,
        "status": user_status,
        "can_verify": user_status == "pending"
    }


@router.get("/get-verification-code")
async def get_verification_code(email: str = Query(...)):
    coll = trial_collection()
    user = await coll.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.get("email_verified", False):
        return {"email": user["email"], "email_verified": True, "message": "Email already verified"}
    user_status = user.get("status", "").lower()
    if user_status != "pending":
        return {"email": user["email"], "status": user_status, "message": f"Cannot get code. User status is: {user_status}"}
    code = user.get("verification_token", "")
    expires = user.get("verification_token_expires")
    if not code:
        raise HTTPException(status_code=404, detail="No verification code found")
    if expires and datetime.utcnow() > expires:
        return {"email": user["email"], "code": code, "expired": True, "expires_at": expires, "message": "Verification code has expired"}
    return {"email": user["email"], "code": code, "expired": False, "expires_at": expires, "message": "Current verification code"}


# OTP Endpoints
@router.post("/send-otp")
async def send_otp_endpoint(phone: str = Form(...)):
    if not re.match(r'^\+?[1-9]\d{1,14}$', phone):
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    coll = otp_collection()
    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)
    if not re.match(r'^\d{4}$', otp):
        raise HTTPException(status_code=500, detail="Invalid OTP generated")
    if not await _send_sms(phone, otp):
        raise HTTPException(status_code=500, detail="Failed to send OTP")
    existing = await coll.find_one({"phone": phone})
    if existing:
        await coll.update_one({"_id": existing["_id"]}, {"$set": {"otp": otp, "expires_at": expires, "verified": False, "updated_at": now}})
    else:
        await coll.insert_one({"phone": phone, "otp": otp, "expires_at": expires, "verified": False, "created_at": now, "updated_at": now})
    return {"status": "OTP sent successfully", "expires_in": OTP_EXPIRY_MINUTES}


@router.post("/resend-otp")
async def resend_otp(phone: str = Form(...)):
    if not re.match(r'^\+?[1-9]\d{1,14}$', phone):
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    coll = otp_collection()
    existing = await coll.find_one({"phone": phone})
    if not existing:
        raise HTTPException(status_code=400, detail="No OTP found. Please request a new OTP.")
    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)
    if not re.match(r'^\d{4}$', otp):
        raise HTTPException(status_code=500, detail="Invalid OTP generated")
    if not await _send_sms(phone, otp):
        raise HTTPException(status_code=500, detail="Failed to resend OTP")
    await coll.update_one({"_id": existing["_id"]}, {"$set": {"otp": otp, "expires_at": expires, "verified": False, "updated_at": now}})
    return {"status": "OTP resent successfully", "expires_in": OTP_EXPIRY_MINUTES}


@router.post("/verify-otp")
async def verify_otp(phone: str = Form(...), otp: str = Form(...)):
    if not re.match(r'^\+?[1-9]\d{1,14}$', phone):
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    if not re.match(r'^\d{4}$', otp):
        raise HTTPException(status_code=400, detail="OTP must be exactly 4 digits")
    coll = otp_collection()
    record = await coll.find_one({"phone": phone})
    if not record:
        raise HTTPException(status_code=400, detail="OTP not found")
    if record.get("verified"):
        return {"status": "Already verified"}
    if datetime.utcnow() > record["expires_at"]:
        raise HTTPException(status_code=400, detail="OTP expired")
    if record["otp"] != otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")
    await coll.update_one({"_id": record["_id"]}, {"$set": {"verified": True, "verified_at": datetime.utcnow()}})
    return {"status": "OTP verified successfully"}


@router.get("/countries")
async def get_all_countries():
    return COUNTRY_CODES


@router.post("/test-signup")
async def test_signup(data: SignupModel):
    print("Received signup data:", data.dict())
    coll = trial_collection()
    result = await coll.insert_one(data.dict())
    return {"status": "success", "message": "Data inserted successfully", "inserted_id": str(result.inserted_id), "received": data.dict()}


@router.get("/all-defaults", response_model=dict)
async def get_all_defaults():
    designations = ["CEO", "COO", "CFO", "CTO", "HR", "Admin", "Manager"]
    industries = [
        "Information Technology", "Software Development", "SaaS (Software as a Service)",
        "Cloud Computing", "PaaS (Platform as a Service)", "IaaS (Infrastructure as a Service)",
        "IT Consulting & Services", "Managed IT Services", "System Integration",
        "Artificial Intelligence / Machine Learning", "Data Analytics / Big Data",
        "Cybersecurity & Information Security", "DevOps & Cloud Infrastructure",
        "Quality Assurance / Software Testing", "IT Infrastructure & Networking",
        "Database Management & Services", "Enterprise Software (ERP / CRM / HRM)",
        "Blockchain & Cryptocurrency", "Internet of Things (IoT)",
        "Augmented Reality (AR) / Virtual Reality (VR)", "Robotics & Industrial Automation",
        "Gaming & Interactive Media", "Mobile Application Development",
        "Web Development & Digital Services", "Business Process Outsourcing (BPO)",
        "Knowledge Process Outsourcing (KPO)", "IT Enabled Services (ITES)",
        "Technical Support Services", "Customer Service / Call Center", "Consulting Services",
        "Management Consulting", "Human Resources & Recruitment", "Accounting & Auditing",
        "Legal Services", "Marketing & Advertising", "Public Relations", "Market Research",
        "Banking & Financial Services", "Investment Banking", "Insurance", "Fintech",
        "Asset Management", "Private Equity / Venture Capital", "Accounting Services",
        "Payment Processing", "Manufacturing", "Automotive Manufacturing",
        "Electronics Manufacturing", "Aerospace & Defense", "Chemical Manufacturing",
        "Food & Beverage Manufacturing", "Textile & Apparel Manufacturing",
        "Pharmaceutical Manufacturing", "Industrial Equipment & Machinery",
        "Construction Materials", "Retail", "E-commerce", "FMCG (Fast Moving Consumer Goods)",
        "Wholesale & Distribution", "Consumer Electronics", "Fashion & Apparel",
        "Jewelry & Luxury Goods", "Furniture & Home Decor", "Sporting Goods",
        "Healthcare Services", "Hospitals & Medical Centers", "Pharmaceuticals",
        "Biotechnology", "Medical Devices", "Diagnostics & Laboratory Services",
        "Telemedicine / Digital Health", "Health Insurance", "Veterinary Services",
        "Education", "Higher Education / Universities", "K-12 Education",
        "E-learning / EdTech", "Professional Training & Coaching", "Corporate Training",
        "Language Schools", "Real Estate", "Real Estate Development", "Property Management",
        "Construction", "Architecture & Design", "Civil Engineering", "Interior Design",
        "Energy & Utilities", "Oil & Gas", "Renewable Energy", "Solar Energy", "Wind Energy",
        "Mining & Metals", "Environmental Services", "Waste Management & Recycling",
        "Transportation & Logistics", "Shipping & Freight", "Airlines & Aviation", "Railway",
        "Courier & Delivery Services", "Warehousing & Storage", "Supply Chain Management",
        "Hospitality", "Hotels & Resorts", "Restaurants & Food Services", "Travel & Tourism",
        "Event Management", "Catering Services", "Telecommunications", "Media & Entertainment",
        "Broadcasting (TV / Radio)", "Film & Video Production", "Music & Audio Production",
        "Publishing", "Printing & Packaging", "Social Media & Content Creation",
        "Influencer Marketing", "Agriculture", "Agribusiness", "Food Processing",
        "Dairy Products", "Fisheries & Aquaculture", "Forestry & Logging",
        "Government / Public Sector", "Defense & Military", "Non-Profit Organization (NGO)",
        "Charitable Organization", "International Development", "Political Organization",
        "Security Services", "Facility Management", "Cleaning Services", "Personal Services",
        "Beauty & Wellness", "Fitness & Sports", "Photography & Videography",
        "Translation & Localization", "Cannabis Industry", "Space Technology",
        "Nanotechnology", "Quantum Computing", "3D Printing / Additive Manufacturing", "Other"
    ]
    return {"designations": sorted(designations), "industries": sorted(industries)}


@router.post("/cleanup-expired-verifications")
async def cleanup_expired_verifications_endpoint(background_tasks: BackgroundTasks):
    background_tasks.add_task(cleanup_expired_verifications)
    return {"status": "cleanup_started", "message": "Cleanup process started in background"}


@router.get("/debug/signups")
async def debug_signups():
    coll = trial_collection()
    signups = await coll.find().to_list(100)
    for signup in signups:
        signup["_id"] = str(signup["_id"])
    return {"total_signups": len(signups), "signups": signups}


@router.post("/check-email")
async def check_email_status(email: str = Form(...)):
    try:
        email = email.lower().strip()
        try:
            domain = email.split("@")[1]
            signup_coll = trial_collection()
            verify_domain = await signup_coll.find_one({"domain": domain})
            if not verify_domain:
                return APIResponse(
                    success=False,
                    message="This email is not registered. Please sign up first."
                )
        except IndexError:
            raise ValueError("Invalid email format")
        
        db = _mongo_client[make_tenant_db_name(domain)]
        employeeColl = db["employees"]
        
        trial_coll = test_users_collection()
        user = await employeeColl.find_one({"official_email": email})
        if not user:
            return {"status": "unregistered", "message": "This email is not registered. Please sign up first."}
        if not user.get("email_verified", False):
            return {"status": "not_verified", "message": "Please verify your email first. Check your inbox for the verification code."}
        
        return APIResponse(
            success=True,
            message="Email is verified. You can proceed to login."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/check-trial-domain")
async def check_trial_domain(email: EmailStr = Query(...)):
    coll = trial_collection()
    base_domain = extract_domain(email)
    if not base_domain:
        raise HTTPException(status_code=400, detail="Invalid email format")
    if base_domain.lower() in {d.lower() for d in FREE_EMAIL_DOMAINS}:
        return {"blocked": True, "type": "free_domain", "message": "Free email domains are not allowed. Please use a corporate email."}
    existing_by_domain = await coll.find_one({"domain": base_domain})
    if existing_by_domain:
        return {"blocked": True, "type": "domain_exists"}
    return {"blocked": False}


@router.post("/cleanup-unverified-signups")
async def cleanup_unverified_signups_endpoint(background_tasks: BackgroundTasks):
    background_tasks.add_task(cleanup_unverified_signups)
    return {"status": "started", "test_mode": True, "expiry_minutes": EXPIRY_MINUTES, "message": f"Cleanup process started in background (deleting > {EXPIRY_MINUTES} minutes old)"}


@router.post("/force-cleanup-unverified-signups")
async def force_cleanup_unverified_signups_endpoint():
    result = await cleanup_unverified_signups()
    return result


@router.get("/cleanup-stats")
async def cleanup_stats_endpoint():
    return await get_cleanup_stats()


@router.post("/cleanup-test/create-test-signup")
async def create_test_signup_endpoint(email: str = None):
    result = await create_test_signup(email)
    return result


@router.post("/cleanup-test/run-full-test")
async def run_full_test_endpoint():
    result = await run_test_cleanup_cycle()
    return result


@router.get("/cleanup-test/config")
async def get_cleanup_config():
    return {
        "test_mode": True,
        "expiry_minutes": EXPIRY_MINUTES,
        "schedule_minutes": SCHEDULE_MINUTES,
        "note": f"Deleting unverified signups older than {EXPIRY_MINUTES} minutes, running every {SCHEDULE_MINUTES} minute(s)",
        "production_note": "Change EXPIRY_MINUTES to 1440 (24 hours) and SCHEDULE_MINUTES to 60 for production"
    }

@router.get("/health")
async def health_check():
    try:
        coll = trial_collection()
        count = await coll.count_documents({})
        return {"status": "healthy", "database": "connected", "total_signups": count, "timestamp": datetime.utcnow().isoformat()}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e), "timestamp": datetime.utcnow().isoformat()}


@router.get("/get-phone")
async def get_verified_phone(email: str = Query(...)):
    try:
        email = email.lower().strip()
        coll = trial_collection()
        user = await coll.find_one({"email": email}, {"_id": 0, "mobile": 1, "countryCode": 1, "email": 1})
        if not user:
            raise HTTPException(status_code=404, detail="Trial user not found")
        if not user.get("mobile") or not user.get("countryCode"):
            raise HTTPException(status_code=404, detail="Phone number not found in record")
        full_phone = f"{user['countryCode']}{user['mobile']}"
        return {"countryCode": user["countryCode"], "mobile": user["mobile"], "fullPhone": full_phone, "email": email}
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error in get-phone endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/get")
async def get_trial(email: Optional[str] = Query(None), domain_id: Optional[str] = Query(None)):
    if not email and not domain_id:
        raise HTTPException(status_code=400, detail="Provide either email or domain_id")
    
    email = email.lower().strip()
    try:
        domain = email.split("@")[1]
    except IndexError:
        raise ValueError("Invalid email format")
    
    db = _mongo_client[make_tenant_db_name(domain)]

    employee_coll = db["employees"]
    coll = trial_collection()

    emp_record = await employee_coll.find_one({"official_email": email})
    if not emp_record:
        raise HTTPException(status_code=404, detail="Employee record not found for this email")
    
    domain_id = emp_record.get("domain_id")

    # query = {"email": email} if email else {"domain_id": domain_id}
    trial = await coll.find_one({"domain_id": domain_id})
    if not trial:
        raise HTTPException(status_code=404, detail="Trial not found")
    return {
        "id": str(trial["_id"]),
        "email": trial["email"],
        "firstName": trial.get("firstName"),
        "lastName": trial.get("lastName"),
        "companyName": trial.get("companyName"),
        "industryType": trial.get("industryType"),
        "designation": trial.get("designation"),
        "trial_start": trial.get("trial_start"),
        "trial_end": trial.get("trial_end"),
        "domain": trial.get("domain"),
        "domain_id": trial.get("domain_id"),
        "countryCode": trial.get("countryCode"),
        "mobile": trial.get("mobile"),
        "email_verified": trial.get("email_verified", False),
        "status": trial.get("status", "unknown")
    }


@router.post("/check-verification-message")
async def check_verification_message(email: str = Form(...)):
    try:
        coll = trial_collection()
        user = await coll.find_one({"email": email})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return {"status": "success", "message_shown": user.get("verification_message_shown", False)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/mark-verification-shown")
async def mark_verification_shown(email: str = Form(...)):
    try:
        coll = trial_collection()
        user = await coll.find_one({"email": email})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {"verification_message_shown": True, "updated_at": datetime.utcnow()}}
        )
        return {"status": "success"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))