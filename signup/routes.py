import os
import random
import string
import urllib.parse
from datetime import datetime, timedelta
from typing import Optional
import secrets
from fastapi import APIRouter, HTTPException, Form, Query, Request, logger
from fastapi.responses import HTMLResponse
import httpx
import re
from bson import ObjectId
import jwt
from pydantic import EmailStr
from otp.utils import generate_otp, otp_collection
from .models import TrialSignup, TrialResponse
from .utils import trial_collection, extract_domain, send_notification, generate_country_codes
from pydantic import BaseModel



class SignupModel(BaseModel):
    countryCode: str
    firstName: str
    lastName: str
    companyName: str
    email: EmailStr
    mobile: str
    agreeTerms: bool
    industryType: str
    designation: str
    country: str
    trial_start: Optional[str] = None
    trial_end: Optional[str] = None
    domain_id: Optional[str] = None

router = APIRouter()
FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "protonmail.com"}
OTP_EXPIRY_MINUTES = 10
COUNTRY_CODES = generate_country_codes()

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
JWT_SECRET = os.getenv("JWT_SECRET", "your-secret-key-here")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24

def create_jwt(user_id: str) -> str:
    """Create JWT token for authenticated user"""
    payload = {
        "user_id": user_id,
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
def get_frontend_base_url() -> str:
    """Return correct frontend base URL (localhost or production)"""
    env = os.getenv("ENVIRONMENT", "development").lower()
    if env == "production":
        return "https://demohrms.ngxcorp.com"
    elif env == "staging":
        return "https://staging-demohrms.ngxcorp.com"
    else:
        return "http://localhost:3000"  

def generate_verification_token() -> str:
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(48))

def send_verification_email(email: str, name: str, verify_link: str):
    subject = "Verify your email - VMASOFT HRMS Trial"
    
    # Make sure the link opens in the same tab
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 30px; border: 1px solid #e0e0e0; border-radius: 12px; background: #ffffff;">
        <h2 style="color: #1a5fb4; text-align: center;">Welcome {name}! 👋</h2>
        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            Thank you for signing up for your <strong>15-day free VMASOFT HRMS trial</strong>.
        </p>
        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            One last step — please verify your email to activate your account:
        </p>

        <!-- Beautiful Button -->
        <div style="text-align: center; margin: 40px 0;">
            <a href="{verify_link}" 
               target="_self"  <!-- Add this to open in same tab -->
               style="background: #1a5fb4; color: white; padding: 16px 40px; text-decoration: none; border-radius: 8px; font-size: 18px; font-weight: bold; display: inline-block;">
                Verify Email Address
            </a>
        </div>

        <p style="font-size: 14px; color: #666; text-align: center;">
            Or copy and paste this link:<br>
            <a href="{verify_link}" target="_self" style="color: #1a5fb4; word-break: break-all;">{verify_link}</a>
        </p>

        <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

        <p style="font-size: 13px; color: #999; text-align: center;">
            This link expires in <strong>24 hours</strong>.<br>
            If you didn't sign up, please ignore this email.
        </p>
    </div>
    """
    send_notification(email, subject, html)

@router.post("/send-otp")
async def send_otp_endpoint(phone: str = Form(...)):
    coll = otp_collection()
    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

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
    coll = otp_collection()
    existing = await coll.find_one({"phone": phone})
    if not existing:
        raise HTTPException(status_code=404, detail="No OTP found. Please request a new OTP.")

    otp = generate_otp()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    if not await _send_sms(phone, otp):
        raise HTTPException(status_code=500, detail="Failed to resend OTP")

    await coll.update_one({"_id": existing["_id"]}, {"$set": {"otp": otp, "expires_at": expires, "verified": False, "updated_at": now}})
    return {"status": "OTP resent successfully", "expires_in": OTP_EXPIRY_MINUTES}

@router.post("/verify-otp")
async def verify_otp(phone: str = Form(...), otp: str = Form(...)):
    coll = otp_collection()
    record = await coll.find_one({"phone": phone})
    if not record:
        raise HTTPException(status_code=404, detail="OTP not found")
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

# Temporary storage for pending signups with automatic cleanup
pending_signups = {}

@router.post("/test-signup")
async def test_signup(data: SignupModel):
    print("Received signup data:", data.dict())

    coll = trial_collection()

    # Insert into MongoDB
    result = await coll.insert_one(data.dict())

    return {
        "status": "success",
        "message": "Data inserted successfully",
        "inserted_id": str(result.inserted_id),
        "received": data.dict()
    }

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
    if designation and not re.match(r"^[a-zA-Z0-9\s&()-]{1,100}$", designation):
        raise HTTPException(status_code=400, detail="Invalid designation format")

    base_domain = extract_domain(email)
    if not base_domain:
        raise HTTPException(status_code=400, detail="Invalid email format")
    if base_domain.lower() in {d.lower() for d in FREE_EMAIL_DOMAINS}:
        raise HTTPException(status_code=400, detail="Free email domains are not allowed. Please use a corporate email.")

    coll = trial_collection()
    if await coll.find_one({"domain": base_domain}):
        raise HTTPException(status_code=400, detail=f"Domain '{base_domain}' is already registered for a trial. please signin to verift OTP")

    # Generate verification data but DON'T save to MongoDB yet
    domain_id = str(ObjectId())
    trial_start = datetime.utcnow()
    trial_end = trial_start + timedelta(days=15)
    verification_token = generate_verification_token()
    token_expires = datetime.utcnow() + timedelta(hours=24)

    # Store signup data temporarily (will auto-delete after 10 minutes)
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
        "created_at": datetime.utcnow(),
        "email_verified": False
    }

    # Store in temporary storage with auto-cleanup
    pending_signups[verification_token] = signup_data

    frontend_base = get_frontend_base_url()

    safe_email = urllib.parse.quote(email)

    verify_link = f"{get_frontend_base_url()}/OrganizationSetup?email={safe_email}&token={verification_token}"

    send_verification_email(email, firstName, verify_link)

    return TrialResponse(
        id=domain_id,  # Use domain_id as temporary ID
        trial_start=trial_start,
        trial_end=trial_end,
        domain_id=domain_id,
        message=f"Welcome {firstName}! Please check your email to verify your account.",
    )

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
        "id": str(trial["_id"]), "email": trial["email"], "companyName": trial.get("companyName"),
        "trial_start": trial.get("trial_start"), "trial_end": trial.get("trial_end"),
        "domain": trial.get("domain"), "domain_id": trial.get("domain_id"),
        "countryCode": trial.get("countryCode"), "mobile": trial.get("mobile"),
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

@router.get("/OrganizationSetup")
async def organization_setup_verification(email: str = Query(...), token: str = Query(...)):
    """
    Handle verification when user clicks the OrganizationSetup link.
    This is where we store data in MongoDB ONLY when user clicks the link.
    """
    coll = trial_collection()
    
    # Check if already verified in MongoDB
    existing_user = await coll.find_one({
        "email": email,
        "email_verified": True
    })
    
    if existing_user:
        frontend_url = get_frontend_base_url()
        redirect_url = f"{frontend_url}/OrganizationSetup?email={urllib.parse.quote(email)}&verified=true"
        return HTMLResponse(f"""
            <h2>Email Already Verified! ✅</h2>
            <p>Redirecting to setup page...</p>
            <script>
                setTimeout(() => {{
                    window.location.href = "{redirect_url}";
                }}, 2000);
            </script>
        """)
    
    # Get pending signup data from temporary storage
    pending_data = pending_signups.get(token)
    
    if not pending_data:
        return HTMLResponse("""
            <h2>Invalid or Expired Verification Link ❌</h2>
            <p>This verification link has expired or is invalid.</p>
            <p>Please request a new verification email.</p>
        """, status_code=400)
    
    # Check if token is expired
    if datetime.utcnow() > pending_data["verification_token_expires"]:
        # Remove expired token
        del pending_signups[token]
        return HTMLResponse("""
            <h2>Verification Link Expired ❌</h2>
            <p>This verification link has expired.</p>
            <p>Please request a new verification email.</p>
        """, status_code=400)
    
    # Check if domain already exists in MongoDB
    if await coll.find_one({"domain": pending_data["domain"]}):
        return HTMLResponse("""
            <h2>Domain Already Registered ❌</h2>
            <p>This domain is already registered for a trial.</p>
        """, status_code=400)
    
    # FINALLY STORE IN MONGODB - Only when user clicks the link
    data_to_store = pending_data.copy()
    data_to_store.update({
        "email_verified": True,
        "verified_at": datetime.utcnow(),
        "used_token": token
    })
    
    # Remove verification token fields before storing
    data_to_store.pop("verification_token", None)
    data_to_store.pop("verification_token_expires", None)
    
    result = await coll.insert_one(data_to_store)
    
    # Remove from pending storage
    del pending_signups[token]
    
    # Create JWT token for the user
    access_token = create_jwt(str(result.inserted_id))
    
    frontend_url = get_frontend_base_url()
    redirect_url = f"{frontend_url}/OrganizationSetup?email={urllib.parse.quote(email)}&verified=true&token={access_token}"

    return HTMLResponse(f"""
        <h2>Email Verified Successfully! 🎉</h2>
        <p>Your email has been verified and your account is now active.</p>
        <p>Redirecting you to organization setup...</p>
        <script>
            setTimeout(() => {{
                window.location.href = "{redirect_url}";
            }}, 3000);
        </script>
    """)

@router.post("/cleanup-expired-tokens")
async def cleanup_expired_tokens():
    """Clean up expired verification tokens from pending_signups"""
    now = datetime.utcnow()
    expired_tokens = [
        token for token, data in pending_signups.items()
        if now > data["verification_token_expires"]
    ]
    
    for token in expired_tokens:
        del pending_signups[token]
    
    return {"cleaned_count": len(expired_tokens)}