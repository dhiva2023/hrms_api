from fastapi import APIRouter, HTTPException, Form
from pydantic import EmailStr
from typing import Optional
from datetime import datetime, timedelta
from bson import ObjectId

from .models import TrialSignup, TrialResponse
from .utils import trial_collection, extract_domain, send_notification, generate_country_codes

router = APIRouter()

FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com"}
COUNTRY_CODES = generate_country_codes()

@router.get("/countries")
async def get_all_countries():
    """Return all countries with their phone codes"""
    return COUNTRY_CODES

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
    """Create a new trial signup with phone number + country code."""

    base_domain = extract_domain(email)
    if not base_domain:
        raise HTTPException(status_code=400, detail="Invalid email format")

    if base_domain in FREE_EMAIL_DOMAINS:
        raise HTTPException(
            status_code=400,
            detail="Free email domains are not allowed. Please use a corporate email.",
        )

    coll = trial_collection()

    existing = await coll.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="User already signed up")

    # Create domain ID (1:1 tied to this signup)
    domain_id = str(ObjectId())

    # Create trial window
    trial_start = datetime.utcnow()
    trial_end = trial_start + timedelta(days=15)

    signup = TrialSignup(
        firstName=firstName,
        lastName=lastName,
        companyName=companyName,
        email=email,
        mobile=mobile,
        countryCode=countryCode,
        agreeTerms=agreeTerms,
        industryType=industryType,
        designation=designation,
        domain=base_domain,
        domain_id=domain_id,
    )

    signup_data = signup.dict()
    signup_data.update({
        "trial_start": trial_start,
        "trial_end": trial_end
    })

    result = await coll.insert_one(signup_data)

    send_notification(email, "Welcome to your 15-day trial!", "Your trial has started successfully!")

    return TrialResponse(
        id=str(result.inserted_id),
        trial_start=trial_start,
        trial_end=trial_end,
        domain_id=domain_id,  # ✅ Explicitly return for frontend
        message=f"Welcome {firstName}, your trial for domain '{base_domain}' (ID: {domain_id}) is active!"
    )

@router.get("/get")
async def get_trial(email: Optional[str] = None, domain_id: Optional[str] = None):
    """Get trial info by email or domain ID."""
    if not email and not domain_id:
        raise HTTPException(status_code=400, detail="Please provide email or domain_id")

    query = {}
    if email:
        query["email"] = email
    if domain_id:
        query["domain_id"] = domain_id

    coll = trial_collection()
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
    }