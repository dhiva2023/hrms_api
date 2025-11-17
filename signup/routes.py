from fastapi import APIRouter, HTTPException, Form
from pydantic import EmailStr
from typing import Optional
from datetime import datetime, timedelta
from bson import ObjectId
import re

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
    # Validate designation format
    if designation and not re.match(r"^[a-zA-Z0-9\s&()-]{1,100}$", designation):
        raise HTTPException(status_code=400, detail="Designation must be 1-100 characters and contain only letters, numbers, spaces, and &()-")

    base_domain = extract_domain(email)
    if not base_domain:
        raise HTTPException(status_code=400, detail="Invalid email format")

    if base_domain.lower() in {domain.lower() for domain in FREE_EMAIL_DOMAINS}:
        raise HTTPException(
            status_code=400,
            detail="Free email domains are not allowed. Please use a corporate email.",
        )

    coll = trial_collection()

    # Check if the domain already exists (only one signup per domain)
    existing_domain = await coll.find_one({"domain": base_domain})
    if existing_domain:
        raise HTTPException(status_code=400, detail=f"Domain '{base_domain}' is already registered for a trial.")

    domain_id = str(ObjectId())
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
        domain_id=domain_id,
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