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

router = APIRouter()

# Constants
FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "protonmail.com"}
OTP_EXPIRY_MINUTES = 10
VERIFICATION_TOKEN_EXPIRY_MINUTES = 120  # 2 hours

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
    
    # Create link to verification page WITH code parameter for auto-fill
    safe_email = urllib.parse.quote(email)
    # Ensure the code is properly included in the URL
    verification_link = f"{frontend_url}/verify-code?email={safe_email}&code={code}"
    
    print(f"📧 Creating verification link for {email}: {verification_link}")
    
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

        <p style="text-align: center; margin: 30px 0;">
            <a href="{verification_link}" 
               style="background: #1a5fb4; color: white; padding: 16px 40px; text-decoration: none; border-radius: 8px; font-size: 18px; font-weight: bold;">
                Click to Auto-Verify
            </a>
        </p>

        <p style="font-size: 14px; color: #666; text-align: center;">
            Or visit:<br>
            <code style="background: #f5f5f5; padding: 4px; border-radius: 4px; word-break: break-all; font-family: monospace; font-size: 12px;">
                {frontend_url}/verify-code?email={safe_email}
            </code>
        </p>

        <div style="margin-top: 30px; padding: 15px; background: #fff3cd; border-radius: 8px;">
            <p style="margin: 0; color: #856404;">
                <strong>Auto-Verify Feature:</strong> Clicking the button will automatically fill and verify your code.
                This link is personalized for you and expires in 2 hours.
            </p>
        </div>

        <div style="margin-top: 20px; padding: 15px; background: #f0f7ff; border-radius: 8px;">
            <p style="margin: 0; color: #1a5fb4; font-size: 14px;">
                <strong>Manual Entry:</strong> If the auto-verify doesn't work, you can manually enter the code: 
                <span style="font-family: monospace; font-weight: bold; font-size: 16px;">{code}</span>
            </p>
        </div>

        <p style="font-size: 12px; color: #999; text-align: center; margin-top: 30px;">
            If you didn't request this signup, please ignore this email.
        </p>
    </div>
    """
    send_notification(email, subject, html)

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
        existing_user = await coll.find_one({"email": email})
        if existing_user:
            if existing_user.get("email_verified", False):
                raise HTTPException(status_code=400, detail="Email already registered. Please sign in.")
            else:
                # Resend verification for pending user
                raise HTTPException(status_code=400, detail="Email verification pending. Please check your email or request a new verification link.")

        # Check if domain already exists and is verified
        if await coll.find_one({"domain": base_domain, "email_verified": True}):
            raise HTTPException(status_code=400, detail=f"Domain '{base_domain}' is already registered for a trial.")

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
            verification_token=verification_token  # Keep for backward compatibility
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
    """
    try:
        print(f"🔍 Email verification link clicked for: {email}")
        
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote(email)
        
        coll = trial_collection()
        
        # Find the user's current verification record
        user = await coll.find_one({
            "email": email,
            "email_verified": False
        })
        
        if not user:
            print(f"❌ No pending verification found for: {email}")
            return RedirectResponse(
                url=f"{frontend_url}/verify-code?email={safe_email}&error=not_found"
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
        
        # Find user by email and verification code
        user = await coll.find_one({
            "email": email,
            "verification_token": verification_code,
            "email_verified": False
        })
        
        if not user:
            # Check if user exists but with wrong code
            user_exists = await coll.find_one({"email": email})
            if user_exists:
                if user_exists.get("email_verified", False):
                    # Already verified - generate token and allow proceeding
                    access_token = create_access_token({
                        "user_id": str(user_exists["_id"]),
                        "email": email,
                        "domain_id": user_exists.get("domain_id")
                    })
                    return VerificationResponse(
                        status="success",
                        message="Email already verified",
                        email=email,
                        domain_id=user_exists.get("domain_id"),
                        access_token=access_token,
                        email_verified=True
                    )
                else:
                    raise HTTPException(
                        status_code=400, 
                        detail="Invalid verification code. Please check and try again."
                    )
            else:
                raise HTTPException(
                    status_code=404, 
                    detail="No account found with this email"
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
                "updated_at": datetime.utcnow()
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
    token: str = Form(None)  # Make token optional for header-based auth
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
                "updated_at": datetime.utcnow()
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
        
        # Generate new 6-digit code
        new_code = generate_verification_token()
        new_expires = datetime.utcnow() + timedelta(minutes=120)  # 2 hours
        
        # Update user with new code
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

# NEW: Auto-verify email endpoint
@router.get("/auto-verify-email")
async def auto_verify_email(
    email: str = Query(...),
    code: str = Query(...)
):
    """
    Auto-verify email when user clicks the link in email
    """
    try:
        print(f"🔍 Auto-verifying email: {email} with code: {code}")
        
        # Validate inputs
        if not email or not code:
            print("❌ Missing email or code")
            raise HTTPException(status_code=400, detail="Email and code are required")
        
        # Check if code is 6 digits
        if len(code) != 6 or not code.isdigit():
            print(f"❌ Invalid code format: {code}")
            raise HTTPException(status_code=400, detail="Invalid verification code format")
        
        coll = trial_collection()
        
        # Find user by email and code
        user = await coll.find_one({
            "email": email,
            "verification_token": code,  # This is your 6-digit code
            "email_verified": False  # Only verify if not already verified
        })
        
        if not user:
            print(f"❌ User not found or already verified: {email}")
            raise HTTPException(status_code=404, detail="Invalid verification code or email already verified")
        
        # Check if code expired
        current_time = datetime.utcnow()
        if current_time > user["verification_token_expires"]:
            print(f"❌ Code expired for: {email}")
            raise HTTPException(status_code=410, detail="Verification code has expired")
        
        # ✅ UPDATE THE DATABASE: Change email_verified to true
        update_result = await coll.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "email_verified": True,  # This is what you wanted
                "status": "verified",
                "verified_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }}
        )
        
        if update_result.modified_count == 0:
            print(f"❌ Failed to update database for: {email}")
            raise HTTPException(status_code=500, detail="Failed to verify email")
        
        print(f"✅ SUCCESS: Email verified for {email}")
        print(f"✅ Database updated: email_verified = True")
        
        # Generate access token
        access_token = create_access_token({
            "user_id": str(user["_id"]),
            "email": email,
            "domain_id": user.get("domain_id")
        })
        
        # Redirect to organization setup page
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote(email)
        
        # Create redirect URL with success parameters
        redirect_url = f"{frontend_url}/OrganizationSetup?email={safe_email}&verified=true&token={access_token}"
        
        print(f"🔀 Redirecting to: {redirect_url}")
        return RedirectResponse(url=redirect_url)
        
    except HTTPException as he:
        print(f"❌ HTTP Error in auto-verify: {he.detail}")
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote(email) if email else ""
        
        # Redirect with appropriate error
        if he.status_code == 404:
            redirect_url = f"{frontend_url}/verify-code?email={safe_email}&error=invalid_code"
        elif he.status_code == 410:
            redirect_url = f"{frontend_url}/verify-code?email={safe_email}&error=expired"
        elif he.status_code == 400:
            redirect_url = f"{frontend_url}/verify-code?email={safe_email}&error=invalid_format"
        else:
            redirect_url = f"{frontend_url}/verify-code?email={safe_email}&error=server_error"
        
        return RedirectResponse(url=redirect_url)
        
    except Exception as e:
        print(f"❌ Error in auto-verify: {str(e)}")
        import traceback
        traceback.print_exc()
        frontend_url = get_frontend_base_url()
        safe_email = urllib.parse.quote(email) if email else ""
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
    
    return {
        "email": user["email"],
        "email_verified": user.get("email_verified", False),
        "needs_verification": not user.get("email_verified", True),
        "status": user.get("status", "unknown")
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
        "email_verified": trial.get("email_verified", False)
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
   