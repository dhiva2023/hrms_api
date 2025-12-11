import os
import random
import re
import urllib.parse
import secrets
import string
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, HTTPException, Form, Query, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse
import httpx
from bson import ObjectId
import jwt
from pydantic import EmailStr
from otp.utils import generate_otp, otp_collection
from .models import SignupModel, TrialSignup, TrialResponse, VerificationResponse
from signup.utils import (
    BACKEND_BASE,
    FRONTEND_BASE,
    send_notification,
    trial_collection,
    extract_domain,
    send_verification_email,
    generate_country_codes,
    ensure_tenant_collection,
    create_access_token,
    get_frontend_base_url,
    get_backend_base_url,
    generate_verification_token,
    cleanup_expired_verifications,
    COUNTRY_CODES
)
from .cleanup import (
    cleanup_unverified_signups, 
    start_cleanup_scheduler,
    stop_cleanup_scheduler,
    get_cleanup_stats,
    create_test_signup,
    run_test_cleanup_cycle,
    EXPIRY_MINUTES,
    SCHEDULE_MINUTES
)

router = APIRouter()
# Constants
FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "protonmail.com"}
OTP_EXPIRY_MINUTES = 10
VERIFICATION_TOKEN_EXPIRY_MINUTES = 120 # 2 hours
# OTP Functions
def generate_otp() -> str:
    return "".join(random.choices(string.digits, k=4))
async def _send_sms(phone: str, otp: str) -> bool:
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
# UPDATED: Verification email function with code in URL for auto-fill
def send_verification_email(email: str, name: str, code: str):
    """Send 6-digit verification code via email with auto-fill link"""
    subject = "Your VMASOFT HRMS Verification Code"
    frontend_url = get_frontend_base_url()
    
    # ⭐ CRITICAL FIX: Use frontend URL with code parameter
    safe_email = urllib.parse.quote_plus(email)
    safe_code = urllib.parse.quote_plus(code)
    
    # ⭐ CHANGE: Auto-verify link goes to FRONTEND, not backend
    # Frontend will auto-fill code and trigger verification
    auto_verify_link = f"{frontend_url}/verify-code?email={safe_email}&code={safe_code}&auto=true"
    
    # Manual verification page link (frontend)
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
                <!-- VERIFICATION BUTTON -->
    <p style="text-align: center; margin: 30px 0;">
        <a href="{auto_verify_link}"
           target="_blank"
           rel="noopener noreferrer"
           style="
             display: inline-block;
             background: #1976d2;
             color: white !important;
             font-size: 18px;
             font-weight: bold;
             padding: 16px 40px;
             border-radius: 8px;
             text-decoration: none;
             box-shadow: 0 4px 15px rgba(25, 118, 210, 0.4);
             margin: 30px 0;
           ">
          Verify & Continue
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
# ⭐ CRITICAL: Ensure these functions return the correct URLs
def get_frontend_base_url() -> str:
    """Get frontend URL - checks environment"""
    base = FRONTEND_BASE.rstrip("/")
    print(f"🌐 Frontend URL: {base}")
    return base
def get_backend_base_url() -> str:
    """Get backend URL - checks environment"""
    base = BACKEND_BASE.rstrip("/")
    print(f"🔧 Backend URL: {base}")
    return base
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
        
        # Validate inputs
        if designation and not re.match(r"^[a-zA-Z0-9\s&()-]{1,100}$", designation):
            raise HTTPException(status_code=400, detail="Invalid designation format")
        base_domain = extract_domain(email)
        if not base_domain:
            raise HTTPException(status_code=400, detail="Invalid email format")
        
        if base_domain.lower() in {d.lower() for d in FREE_EMAIL_DOMAINS}:
            raise HTTPException(status_code=400, detail="Free email domains are not allowed. Please use a corporate email.")
        coll = trial_collection()
        
        # Check if email already exists (any status)
                # CHECK 1: Same email already used?
        existing_user = await coll.find_one({"email": email})
        if existing_user:
            if existing_user.get("email_verified", False):
                raise HTTPException(
                    status_code=400,
                    detail="This email is already registered and verified. Please sign in."
                )
            else:
                raise HTTPException(
                    status_code=400,
                    detail="A verification email was already sent to this address. Please check your inbox/spam."
                )
        # Check if domain already exists and is verified
                # === MAIN FIX: BLOCK SAME DOMAIN EVEN IF NOT VERIFIED ===
        existing_by_domain = await coll.find_one({"domain": base_domain})
        if existing_by_domain:
            existing_email = existing_by_domain.get("email", "unknown")
            raise HTTPException(
                status_code=400,
                detail= f"A trial has already been requested for your domain '{base_domain}' "
                       f"using '{existing_email}'. "
                       "Please check that email for the verification link."
            )
        domain_id = str(ObjectId())
        trial_start = datetime.utcnow()
        trial_end = trial_start + timedelta(days=15)
        verification_token = generate_verification_token()
        token_expires = datetime.utcnow() + timedelta(minutes=VERIFICATION_TOKEN_EXPIRY_MINUTES)
        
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
            "status": "pending",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        # Store in main collection
        result = await coll.insert_one(signup_data)
        print(f"✅ Signup data stored with ID: {result.inserted_id}")
        
        # Verify data was stored
        stored_data = await coll.find_one({"_id": result.inserted_id})
        if stored_data:
            print(f"✅ Data verification: Token = {stored_data.get('verification_token')}")
            print(f"✅ Data verification: Expires = {stored_data.get('verification_token_expires')}")
        
        # Send verification email with 6-digit code and auto-fill link
        print(f"📧 Sending verification email to: {email}")
        send_verification_email(email, firstName, verification_token)
        return TrialResponse(
            id=domain_id,
            trial_start=trial_start,
            trial_end=trial_end,
            domain_id=domain_id,
            message=f"Welcome {firstName}! Please check your email for the 6-digit verification code.",
            verification_token=verification_token # Keep for backward compatibility
        )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error during signup: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error during signup")
# UPDATED: Verify-email GET endpoint with auto-fill functionality
@router.get("/verify-email")
async def verify_email_get(
    request: Request,
    email: str = Query(...),
    token: Optional[str] = Query(None)
):
    """
    Redirect to verification code page with code parameter for auto-fill
    This endpoint handles clicks from email verification links
    Prevents access if already verified
    """
    try:
        print(f"🔍 Email verification link clicked for: {email}")
        
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote(email)
        
        coll = trial_collection()
        
        # Find the user
        user = await coll.find_one({"email": email})
        
        if not user:
            print(f"❌ No user found for: {email}")
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={safe_email}&error=not_found"
            )
        
        # ⭐ CRITICAL CHECK: If already verified, redirect to login
        if user.get("email_verified", False):
            print(f"⚠️ Email already verified, redirecting to login: {email}")
            return RedirectResponse(
                url=f"{frontend_url}/login?email={safe_email}&message=already_verified"
            )
        
        # ⭐⭐ NEW CHECK: Check if status is "pending"
        user_status = user.get("status", "").lower()
        if user_status != "pending":
            print(f"❌ User status is not 'pending': {user_status}")
            
            # Determine appropriate message
            if user_status == "verified":
                message = "already_verified"
            elif user_status == "expired":
                message = "verification_expired"
            elif user_status == "rejected":
                message = "verification_rejected"
            elif user_status == "approved":
                message = "already_approved"
            elif user_status == "suspended":
                message = "account_suspended"
            else:
                message = f"invalid_status_{user_status}"
            
            return RedirectResponse(
                url=f"{frontend_url}/login?email={safe_email}&message={message}"
            )
        
        # Get the verification code from the database
        verification_code = user.get("verification_token")
        
        if not verification_code or len(verification_code) != 6:
            print(f"❌ Invalid verification code format for: {email}")
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={safe_email}&error=invalid_code"
            )
        
        # Check if the code has expired
        token_expires = user.get("verification_token_expires")
        if token_expires and datetime.utcnow() > token_expires:
            print(f"⏰ Verification code expired for: {email}")
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={safe_email}&error=expired"
            )
        
        # Redirect with the code parameter for auto-fill
        redirect_url = f"{frontend_url}/verify-code?email={safe_email}&code={verification_code}"
        print(f"✅ Redirecting to verify-code page with auto-fill: {redirect_url}")
        
        return RedirectResponse(url=redirect_url)
        
    except Exception as e:
        print(f"❌ Redirect error: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        frontend_url = get_frontend_base_url()
        return RedirectResponse(
            url=f"{frontend_url}/verify-code?error=server_error"
        )
# UPDATED: Verify email with code endpoint
@router.post("/verify-email-code", response_model=VerificationResponse)
async def verify_email_with_code(
    email: EmailStr = Form(...),
    verification_code: str = Form(...)
):
    """
    Verify email using 6-digit code
    This is called when the user clicks "Verify & Continue"
    """
    try:
        print(f"🔐 Verifying email: {email} with code: ***{verification_code[-2:]}")
        
        # Validate code format - must be exactly 6 digits
        if not re.match(r"^\d{6}$", verification_code):
            raise HTTPException(
                status_code=400,
                detail="Verification code must be exactly 6 digits"
            )
        
        coll = trial_collection()
        
        # Find user by email
        user = await coll.find_one({"email": email})
        
        if not user:
            raise HTTPException(
                status_code=404,
                detail="No account found with this email"
            )
        
        # ⭐ CHECK: If already verified, generate token and return success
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
        
        # ⭐⭐ NEW CRITICAL CHECK: Only allow if status is "pending"
        user_status = user.get("status", "").lower()
        if user_status != "pending":
            raise HTTPException(
                status_code=400,
                detail=f"Verification not allowed. Current status: {user_status}. Please contact support."
            )
        
        # Check if code matches
        stored_code = user.get("verification_token")
        if stored_code != verification_code:
            raise HTTPException(
                status_code=400,
                detail="Invalid verification code. Please check and try again."
            )
        
        # Check code expiration
        current_time = datetime.utcnow()
        token_expires = user.get("verification_token_expires")
        
        if token_expires and current_time > token_expires:
            print(f"⏰ Verification code expired for: {email}")
            raise HTTPException(
                status_code=410,
                detail="This verification code has expired. Please request a new code."
            )
        
        # ✅ CODE IS VALID - Update user to verified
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
            raise HTTPException(
                status_code=500,
                detail="Failed to verify email. Please try again."
            )
        
        # Create tenant collection for the domain
        try:
            domain = user.get("domain")
            if domain:
                await ensure_tenant_collection(domain)
                print(f"✅ Tenant collection ensured for domain: {domain}")
        except Exception as e:
            print(f"⚠️ Tenant collection creation failed (non-critical): {e}")
        
        # Generate access token for the user
        access_token = create_access_token({
            "user_id": str(user["_id"]),
            "email": email,
            "domain_id": user.get("domain_id")
        })
        
        print(f"🎉 EMAIL SUCCESSFULLY VERIFIED for: {email}")
        print(f"🔑 Access token generated")
        print(f"🏷️ Domain ID: {user.get('domain_id')}")
        
        return VerificationResponse(
            status="success",
            message="Email verified successfully!",
            email=email,
            domain_id=user.get("domain_id"),
            access_token=access_token,
            email_verified=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Verification error: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during verification"
        )
# Keep old POST endpoint for backward compatibility (optional)
@router.post("/verify-email", response_model=VerificationResponse)
async def verify_email_post(
    request: Request,
    email: str = Form(...),
    token: str = Form(None) # Make token optional for header-based auth
):
    """
    POST endpoint for email verification with secure token handling
    (Kept for backward compatibility)
    """
    try:
        print(f"🔍 POST Verification - Email: {email}")
        
        # Get token from form or header
        verification_token = token
        if not verification_token:
            verification_token = request.headers.get("X-Verification-Token")
        
        if not verification_token:
            print(f"❌ No verification token provided for: {email}")
            raise HTTPException(status_code=401, detail="Verification token required")
        
        print(f"🔍 Token found (first 10 chars): {verification_token[:10]}...")
        
        coll = trial_collection()
        
        # Find user by email and token
        user = await coll.find_one({
            "email": email,
            "verification_token": verification_token
        })
        
        if not user:
            print(f"❌ Invalid verification token for: {email}")
            raise HTTPException(status_code=404, detail="Invalid verification token")
        
        # Check if already verified
        if user.get("email_verified", False):
            print(f"✅ User already verified: {email}")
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
        
        # ⭐⭐ NEW CHECK: Check if status is "pending"
        user_status = user.get("status", "").lower()
        if user_status != "pending":
            raise HTTPException(
                status_code=400,
                detail=f"Verification not allowed. Current status: {user_status}"
            )
        
        # Check token expiration
        current_time = datetime.utcnow()
        if current_time > user["verification_token_expires"]:
            print(f"❌ Token expired for: {email}")
            raise HTTPException(status_code=410, detail="Verification token expired")
        
        # Update user to verified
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
        
        # Create tenant collection
        try:
            await ensure_tenant_collection(user["domain"])
            print(f"✅ Tenant collection ensured for: {user['domain']}")
        except Exception as e:
            print(f"⚠️ Tenant collection creation failed: {e}")
        
        # Generate access token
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
        print(f"❌ Verification error: {str(e)}")
        import traceback
        print(f"❌ Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error during verification")
# UPDATED: Resend verification code endpoint
@router.post("/resend-verification-code")
async def resend_verification_code(email: str = Form(...)):
    """
    Resend 6-digit verification code with auto-fill link
    """
    try:
        print(f"📧 Resend verification code requested for: {email}")
        
        coll = trial_collection()
        
        # Find user by email (not yet verified)
        user = await coll.find_one({
            "email": email,
            "email_verified": False
        })
        
        if not user:
            # Check if already verified
            verified_user = await coll.find_one({
                "email": email,
                "email_verified": True
            })
            if verified_user:
                raise HTTPException(
                    status_code=400,
                    detail="Email is already verified. Please proceed to login."
                )
            else:
                raise HTTPException(
                    status_code=404,
                    detail="No pending verification found for this email"
                )
        
        # ⭐⭐ NEW CHECK: Check if status is "pending" before resending
        user_status = user.get("status", "").lower()
        if user_status != "pending":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot resend verification code. Current status: {user_status}"
            )
        
        # Generate new 6-digit code
        new_code = generate_verification_token()
        new_expires = datetime.utcnow() + timedelta(minutes=120) # 2 hours
        
        # Update user with new code
        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "verification_token": new_code,
                "verification_token_expires": new_expires,
                "updated_at": datetime.utcnow(),
                "status": "pending" # Ensure status remains pending
            }}
        )
        
        if update_result.modified_count == 0:
            raise HTTPException(
                status_code=500,
                detail="Failed to generate new verification code"
            )
        
        # Send new verification email with code and auto-fill link
        first_name = user.get("firstName", "User")
        send_verification_email(email, first_name, new_code)
        
        print(f"✅ New verification code sent to: {email}")
        
        return {
            "status": "success",
            "message": "New verification code sent! Please check your email."
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error resending verification code: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to resend verification code"
        )
# UPDATED: Check verification status endpoint
@router.post("/check-verification-status")
async def check_verification_status(email: str = Form(...)):
    """
    Check if email is verified
    Used by frontend to determine if user needs verification
    """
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
        raise HTTPException(
            status_code=500,
            detail="Failed to check verification status"
        )
# UPDATED: Auto-verify email endpoint with proper status checks
@router.get("/auto-verify-email")
async def auto_verify_email(
    email: str = Query(...),
    code: str = Query(...)
):
    """
    Auto-verify email when user clicks the link in email
    Single-use verification link - redirects to appropriate page
    Only allows verification if status is "pending"
    """
    try:
        email = urllib.parse.unquote_plus(email)
        code = urllib.parse.unquote_plus(code)
        
        print(f"🔍 Auto-verify request - Email: {email}, Code: {code}")
        
        if not email or not code:
            print("❌ Missing email or code")
            frontend_url = get_frontend_base_url()
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=invalid_request"
            )
        
        if len(code) != 6 or not code.isdigit():
            print(f"❌ Invalid code format: {code}")
            frontend_url = get_frontend_base_url()
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=invalid_code"
            )
        
        coll = trial_collection()
        user = await coll.find_one({"email": email})
        
        if not user:
            print(f"❌ User not found: {email}")
            frontend_url = get_frontend_base_url()
            return RedirectResponse(
                url=f"{frontend_url}/signup?error=user_not_found"
            )
        
        # ⭐ CRITICAL CHECK: If already verified, redirect to login with message
        if user.get("email_verified", False):
            print(f"⚠️ Email already verified: {email}")
            frontend_url = get_frontend_base_url()
            safe_email = urllib.parse.quote_plus(email)
            return RedirectResponse(
                url=f"{frontend_url}/login?email={safe_email}&message=already_verified"
            )
        
        # ⭐⭐ CRITICAL CHECK: Check if status is "pending"
        user_status = user.get("status", "").lower()
        if user_status != "pending":
            print(f"❌ User status is not 'pending': {user_status}")
            frontend_url = get_frontend_base_url()
            safe_email = urllib.parse.quote_plus(email)
            
            # Determine appropriate message based on status
            if user_status == "verified":
                message = "already_verified"
            elif user_status == "expired":
                message = "verification_expired"
            elif user_status == "rejected":
                message = "verification_rejected"
            elif user_status == "approved":
                message = "already_approved"
            elif user_status == "suspended":
                message = "account_suspended"
            else:
                message = f"invalid_status_{user_status}"
            
            return RedirectResponse(
                url=f"{frontend_url}/login?email={safe_email}&message={message}"
            )
        
        # CHECK: Verify the code matches
        stored_code = user.get("verification_token")
        if stored_code != code:
            print(f"❌ Code mismatch - Expected: {stored_code}, Got: {code}")
            frontend_url = get_frontend_base_url()
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=invalid_code"
            )
        
        # CHECK: Verify code hasn't expired
        current_time = datetime.utcnow()
        token_expires = user.get("verification_token_expires")
        
        if not token_expires or current_time > token_expires:
            print(f"❌ Code expired for: {email}")
            frontend_url = get_frontend_base_url()
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=expired"
            )
        
        # ✅ ALL CHECKS PASSED - Update database
        print(f"✅ All checks passed. Verifying email: {email}")
        
        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "email_verified": True,
                "status": "verified", # Change status from "pending" to "verified"
                "verified_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                # IMPORTANT: Clear the verification token so it can't be reused
                "verification_token": None,
                "verification_token_expires": None
            }}
        )
        
        if update_result.modified_count == 0:
            print(f"❌ Database update failed for: {email}")
            frontend_url = get_frontend_base_url()
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={urllib.parse.quote_plus(email)}&error=verification_failed"
            )
        
        print(f"✅ SUCCESS: Email verified and token cleared for {email}")
        print(f"📊 Status updated from 'pending' to 'verified'")
        
        # Create tenant collection
        try:
            domain = user.get("domain")
            if domain:
                await ensure_tenant_collection(domain)
                print(f"✅ Tenant collection ensured for domain: {domain}")
        except Exception as e:
            print(f"⚠️ Tenant collection creation failed (non-critical): {e}")
        
        # Generate access token
        access_token = create_access_token({
            "user_id": str(user["_id"]),
            "email": email,
            "domain_id": user.get("domain_id")
        })
        
        # ⭐ REDIRECT TO ORGANIZATION SETUP PAGE (only if status was pending and is now verified)
        frontend_url = get_frontend_base_url()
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
        return RedirectResponse(
            url=f"{frontend_url}/verify-code?email={safe_email}&error=server_error"
        )
# Check if verification is needed
@router.get("/check-verification-needed")
async def check_verification_needed(email: str = Query(...)):
    """
    Check if user needs to verify their email
    """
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
        "can_verify": user_status == "pending" # ⭐ NEW: Indicates if user can verify
    }
# Get current verification code (for debugging/testing)
@router.get("/get-verification-code")
async def get_verification_code(email: str = Query(...)):
    """
    Get the current verification code for an email (for debugging/testing)
    """
    coll = trial_collection()
    
    user = await coll.find_one({"email": email})
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.get("email_verified", False):
        return {
            "email": user["email"],
            "email_verified": True,
            "message": "Email already verified"
        }
    
    # ⭐ CHECK: Only show code if status is "pending"
    user_status = user.get("status", "").lower()
    if user_status != "pending":
        return {
            "email": user["email"],
            "status": user_status,
            "message": f"Cannot get code. User status is: {user_status}"
        }
    
    code = user.get("verification_token", "")
    expires = user.get("verification_token_expires")
    
    if not code:
        raise HTTPException(status_code=404, detail="No verification code found")
    
    # Check if expired
    if expires and datetime.utcnow() > expires:
        return {
            "email": user["email"],
            "code": code,
            "expired": True,
            "expires_at": expires,
            "message": "Verification code has expired"
        }
    
    return {
        "email": user["email"],
        "code": code,
        "expired": False,
        "expires_at": expires,
        "message": "Current verification code"
    }
# OTP Endpoints
@router.post("/send-otp")
async def send_otp_endpoint(phone: str = Form(...)):
    # Validate phone number format
    if not re.match(r'^\+?[1-9]\d{1,14}$', phone):
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    
    coll = otp_collection()
    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)
    # Validate OTP is exactly 4 digits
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
    # Validate phone number format
    if not re.match(r'^\+?[1-9]\d{1,14}$', phone):
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    
    coll = otp_collection()
    existing = await coll.find_one({"phone": phone})
    if not existing:
        raise HTTPException(status_code=400, detail="No OTP found. Please request a new OTP.")
    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)
    # Validate OTP is exactly 4 digits
    if not re.match(r'^\d{4}$', otp):
        raise HTTPException(status_code=500, detail="Invalid OTP generated")
    if not await _send_sms(phone, otp):
        raise HTTPException(status_code=500, detail="Failed to resend OTP")
    await coll.update_one({"_id": existing["_id"]}, {"$set": {"otp": otp, "expires_at": expires, "verified": False, "updated_at": now}})
    return {"status": "OTP resent successfully", "expires_in": OTP_EXPIRY_MINUTES}
@router.post("/verify-otp")
async def verify_otp(phone: str = Form(...), otp: str = Form(...)):
    # Validate phone number format
    if not re.match(r'^\+?[1-9]\d{1,14}$', phone):
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    
    # Validate OTP is exactly 4 digits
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
# Other endpoints
@router.get("/countries")
async def get_all_countries():
    return COUNTRY_CODES
@router.post("/test-signup")
async def test_signup(data: SignupModel):
    print("Received signup data:", data.dict())
    coll = trial_collection()
    result = await coll.insert_one(data.dict())
    return {
        "status": "success",
        "message": "Data inserted successfully",
        "inserted_id": str(result.inserted_id),
        "received": data.dict()
    }
@router.get("/get")
async def get_trial(email: Optional[str] = Query(None), domain_id: Optional[str] = Query(None)):
    if not email and not domain_id:
        raise HTTPException(status_code=400, detail="Provide either email or domain_id")
    
    coll = trial_collection()
    query = {"email": email} if email else {"domain_id": domain_id}
    trial = await coll.find_one(query)
    
    if not trial:
        raise HTTPException(status_code=404, detail="Trial not found")
    
    return {
        "id": str(trial["_id"]),
        "email": trial["email"],
        "companyName": trial.get("companyName"),
        "trial_start": trial.get("trial_start"),
        "trial_end": trial.get("trial_end"),
        "domain": trial.get("domain"),
        "domain_id": trial.get("domain_id"),
        "countryCode": trial.get("countryCode"),
        "mobile": trial.get("mobile"),
        "email_verified": trial.get("email_verified", False),
        "status": trial.get("status", "unknown") # ⭐ ADDED: Include status
    }
@router.get("/all-defaults", response_model=dict)
async def get_all_defaults():
    """Return default designations and all industry types."""
    
    designations = [
        "CEO",
        "COO",
        "CFO",
        "CTO",
        "HR",
        "Admin",
        "Manager",
    ]
    industries = [
        "Information Technology",
        "Software Development",
        "SaaS (Software as a Service)",
        "Cloud Computing",
        "PaaS (Platform as a Service)",
        "IaaS (Infrastructure as a Service)",
        "IT Consulting & Services",
        "Managed IT Services",
        "System Integration",
        "Artificial Intelligence / Machine Learning",
        "Data Analytics / Big Data",
        "Cybersecurity & Information Security",
        "DevOps & Cloud Infrastructure",
        "Quality Assurance / Software Testing",
        "IT Infrastructure & Networking",
        "Database Management & Services",
        "Enterprise Software (ERP / CRM / HRM)",
        "Blockchain & Cryptocurrency",
        "Internet of Things (IoT)",
        "Augmented Reality (AR) / Virtual Reality (VR)",
        "Robotics & Industrial Automation",
        "Gaming & Interactive Media",
        "Mobile Application Development",
        "Web Development & Digital Services",
        "Business Process Outsourcing (BPO)",
        "Knowledge Process Outsourcing (KPO)",
        "IT Enabled Services (ITES)",
        "Technical Support Services",
        "Customer Service / Call Center",
        "Consulting Services",
        "Management Consulting",
        "Human Resources & Recruitment",
        "Accounting & Auditing",
        "Legal Services",
        "Marketing & Advertising",
        "Public Relations",
        "Market Research",
        "Banking & Financial Services",
        "Investment Banking",
        "Insurance",
        "Fintech",
        "Asset Management",
        "Private Equity / Venture Capital",
        "Accounting Services",
        "Payment Processing",
        "Manufacturing",
        "Automotive Manufacturing",
        "Electronics Manufacturing",
        "Aerospace & Defense",
        "Chemical Manufacturing",
        "Food & Beverage Manufacturing",
        "Textile & Apparel Manufacturing",
        "Pharmaceutical Manufacturing",
        "Industrial Equipment & Machinery",
        "Construction Materials",
        "Retail",
        "E-commerce",
        "FMCG (Fast Moving Consumer Goods)",
        "Wholesale & Distribution",
        "Consumer Electronics",
        "Fashion & Apparel",
        "Jewelry & Luxury Goods",
        "Furniture & Home Decor",
        "Sporting Goods",
        "Healthcare Services",
        "Hospitals & Medical Centers",
        "Pharmaceuticals",
        "Biotechnology",
        "Medical Devices",
        "Diagnostics & Laboratory Services",
        "Telemedicine / Digital Health",
        "Health Insurance",
        "Veterinary Services",
        "Education",
        "Higher Education / Universities",
        "K-12 Education",
        "E-learning / EdTech",
        "Professional Training & Coaching",
        "Corporate Training",
        "Language Schools",
        "Real Estate",
        "Real Estate Development",
        "Property Management",
        "Construction",
        "Architecture & Design",
        "Civil Engineering",
        "Interior Design",
        "Energy & Utilities",
        "Oil & Gas",
        "Renewable Energy",
        "Solar Energy",
        "Wind Energy",
        "Mining & Metals",
        "Environmental Services",
        "Waste Management & Recycling",
        "Transportation & Logistics",
        "Shipping & Freight",
        "Airlines & Aviation",
        "Railway",
        "Courier & Delivery Services",
        "Warehousing & Storage",
        "Supply Chain Management",
        "Hospitality",
        "Hotels & Resorts",
        "Restaurants & Food Services",
        "Travel & Tourism",
        "Event Management",
        "Catering Services",
        "Telecommunications",
        "Media & Entertainment",
        "Broadcasting (TV / Radio)",
        "Film & Video Production",
        "Music & Audio Production",
        "Publishing",
        "Printing & Packaging",
        "Social Media & Content Creation",
        "Influencer Marketing",
        "Agriculture",
        "Agribusiness",
        "Food Processing",
        "Dairy Products",
        "Fisheries & Aquaculture",
        "Forestry & Logging",
        "Government / Public Sector",
        "Defense & Military",
        "Non-Profit Organization (NGO)",
        "Charitable Organization",
        "International Development",
        "Political Organization",
        "Security Services",
        "Facility Management",
        "Cleaning Services",
        "Personal Services",
        "Beauty & Wellness",
        "Fitness & Sports",
        "Photography & Videography",
        "Translation & Localization",
        "Cannabis Industry",
        "Space Technology",
        "Nanotechnology",
        "Quantum Computing",
        "3D Printing / Additive Manufacturing",
        "Other"
    ]
    return {
        "designations": sorted(designations),
        "industries": sorted(industries)
    }
# Background tasks and cleanup
@router.post("/cleanup-expired-verifications")
async def cleanup_expired_verifications_endpoint(background_tasks: BackgroundTasks):
    """Trigger cleanup of expired verification records"""
    background_tasks.add_task(cleanup_expired_verifications)
    return {"status": "cleanup_started", "message": "Cleanup process started in background"}
@router.get("/debug/signups")
async def debug_signups():
    """Debug endpoint to see all signups"""
    coll = trial_collection()
    signups = await coll.find().to_list(100)
    
    # Convert ObjectId to string for JSON serialization
    for signup in signups:
        signup["_id"] = str(signup["_id"])
    
    return {
        "total_signups": len(signups),
        "signups": signups
    }

@router.post("/check-email")
async def check_email_status(email: str = Form(...)):
    """Check if email is registered and verified"""
    try:
        from signup.utils import trial_collection
        
        email = email.lower().strip()
        trial_coll = trial_collection()
        
        user = await trial_coll.find_one({"email": email})
        
        # Scenario 1: Unregistered
        if not user:
            return {
                "status": "unregistered",
                "message": "This email is not registered. Please sign up first."
            }
        
        # Scenario 2: Not verified
        if not user.get("email_verified", False):
            return {
                "status": "not_verified",
                "message": "Please verify your email first. Check your inbox for the verification code."
            }
        
        # Scenario 3: Verified
        return {
            "status": "verified",
            "message": "Email verified"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
from .cleanup import (
    cleanup_unverified_signups, 
    start_cleanup_scheduler,
    stop_cleanup_scheduler,
    get_cleanup_stats,
    create_test_signup,
    run_test_cleanup_cycle,
    EXPIRY_MINUTES,
    SCHEDULE_MINUTES
)

# Add these routes to your existing router
@router.post("/cleanup-unverified-signups")
async def cleanup_unverified_signups_endpoint(background_tasks: BackgroundTasks):
    """
    Manual endpoint to trigger cleanup
    Useful for testing or manual cleanup
    """
    background_tasks.add_task(cleanup_unverified_signups)
    return {
        "status": "started",
        "test_mode": True,
        "expiry_minutes": EXPIRY_MINUTES,
        "message": f"Cleanup process started in background (deleting > {EXPIRY_MINUTES} minutes old)"
    }

@router.post("/force-cleanup-unverified-signups")
async def force_cleanup_unverified_signups_endpoint():
    """
    Force immediate cleanup (synchronous)
    Use with caution - blocks until complete
    """
    result = await cleanup_unverified_signups()
    return result

@router.get("/cleanup-stats")
async def cleanup_stats_endpoint():
    """
    Get statistics about unverified signups that would be cleaned up
    Does NOT delete anything - just reports
    """
    return await get_cleanup_stats()

@router.post("/cleanup-test/create-test-signup")
async def create_test_signup_endpoint(email: str = None):
    """
    Create a test signup for cleanup testing
    The signup will be created with timestamp 5 minutes ago
    So it's immediately eligible for cleanup
    """
    result = await create_test_signup(email)
    return result

@router.post("/cleanup-test/run-full-test")
async def run_full_test_endpoint():
    """
    Run a complete test cycle:
    1. Create test signup
    2. Show stats
    3. Run cleanup
    4. Show final stats
    """
    result = await run_test_cleanup_cycle()
    return result

@router.get("/cleanup-test/config")
async def get_cleanup_config():
    """
    Get current cleanup configuration
    """
    return {
        "test_mode": True,
        "expiry_minutes": EXPIRY_MINUTES,
        "schedule_minutes": SCHEDULE_MINUTES,
        "note": f"Deleting unverified signups older than {EXPIRY_MINUTES} minutes, running every {SCHEDULE_MINUTES} minute(s)",
        "production_note": "Change EXPIRY_MINUTES to 1440 (24 hours) and SCHEDULE_MINUTES to 60 for production"
    }


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        coll = trial_collection()
        count = await coll.count_documents({})
        return {
            "status": "healthy",
            "database": "connected",
            "total_signups": count,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }