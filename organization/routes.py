import json
import os
import io
from pathlib import Path
from typing import Optional
import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Request, UploadFile, File, Form
from fastapi.responses import JSONResponse
from PIL import Image
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from pymongo.collection import Collection

from signup.utils import trial_collection
from .models import OrganizationResponse, OrganizationBase
from .utils import get_organization_collection

router = APIRouter()
logger = logging.getLogger(__name__)

# ============================
# Environment Configuration
# ============================
USE_S3 = True

# Your Contabo S3 credentials
S3_ACCESS_KEY = "c1735a833c0b52f1e98ae80eb24c2a46"
S3_SECRET_KEY = "cd1f9de28cdb2fe3bac50f2aa2797f1c"
S3_BUCKET_NAME = "yenerp1"
S3_ENDPOINT_URL = "https://sin1.contabostorage.com"
S3_TENANT_ID = "c165fc5d31cc478399748a550bc96fd3"
S3_UPLOAD_DIR = "hrms/logos"

# For Contabo S3, the access key should include tenant ID
S3_ACCESS_KEY_WITH_TENANT = f"{S3_TENANT_ID}:{S3_ACCESS_KEY}"

if USE_S3:
    s3_client = boto3.client(
        's3',
        endpoint_url=S3_ENDPOINT_URL,
        aws_access_key_id=S3_ACCESS_KEY_WITH_TENANT,
        aws_secret_access_key=S3_SECRET_KEY,
        config=Config(
            signature_version='s3',
            s3={'addressing_style': 'path'},
            connect_timeout=30,
            read_timeout=60,
            retries={'max_attempts': 3}
        )
    )
    
    # Test connection
    try:
        s3_client.head_bucket(Bucket=S3_BUCKET_NAME)
        logger.info("✅ S3 storage configured and connected successfully")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        logger.error(f"❌ S3 connection failed: {error_code} - {e}")
        if error_code == '403':
            logger.error("Access denied. Check if tenant ID is correct and permissions are set.")
        elif error_code == '404':
            logger.error("Bucket not found. Check bucket name.")
        USE_S3 = False
        s3_client = None
else:
    logger.info("🔧 S3 not configured, using local storage")
    s3_client = None

# ============================
# Local Storage Configuration
# ============================
LOCAL_UPLOAD_DIR = "./uploads/logos"
os.makedirs(LOCAL_UPLOAD_DIR, exist_ok=True)
API_BASE_URL = os.getenv("NEXT_PUBLIC_API_BASE_URL", "http://192.168.1.113:8001/hrmsapi").rstrip("/")

# ============================
# Image Processing Functions
# ============================
def compress_and_convert_image(image_bytes: bytes, max_size: int = 800) -> tuple[bytes, str]:
    """Compress image and convert to WebP format"""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        
        # Handle different image modes
        if image.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', image.size, (255, 255, 255))
            if image.mode == 'P':
                image = image.convert('RGBA')
            background.paste(image, mask=image.split()[-1] if image.mode == 'RGBA' else None)
            image = background
        elif image.mode != 'RGB':
            image = image.convert('RGB')

        # Resize if too large
        width, height = image.size
        if max(width, height) > max_size:
            ratio = max_size / max(width, height)
            new_size = (int(width * ratio), int(height * ratio))
            image = image.resize(new_size, Image.Resampling.LANCZOS)

        # Convert to WebP
        buffer = io.BytesIO()
        image.save(buffer, format="WebP", quality=85, optimize=True, method=6)
        return buffer.getvalue(), "image/webp"
        
    except Exception as e:
        logger.error(f"Image processing failed: {e}")
        return image_bytes, "image/jpeg"

def validate_image_file(file_bytes: bytes, filename: str) -> None:
    """Validate image file before processing"""
    if len(file_bytes) > 3 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image size must be less than 3MB")
    
    allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
    file_ext = os.path.splitext(filename.lower())[1]
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail="Invalid image format. Use JPG, PNG, GIF, BMP, or WebP")

# ============================
# Storage Functions
# ============================
async def upload_to_s3(file_bytes: bytes, filename: str, tenant_id: str) -> str:
    """Upload file to Contabo S3 with proper tenant authentication"""
    try:
        unique_filename = f"{uuid.uuid4().hex[:12]}.webp"
        key = f"{S3_UPLOAD_DIR}/{unique_filename}"
        
        logger.info(f"📤 Uploading to S3 - Bucket: {S3_BUCKET_NAME}, Key: {key}")
        
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=key,
            Body=file_bytes,
            ACL='public-read',
            ContentType='image/webp',
            CacheControl='public, max-age=31536000'
        )

        public_url = f"{S3_ENDPOINT_URL}/{S3_BUCKET_NAME}/{key}"
        logger.info(f"✅ Logo uploaded to S3: {public_url}")
        return public_url

    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_message = e.response['Error']['Message']
        logger.error(f"❌ S3 upload failed: {error_code} - {error_message}")
        
        if error_code == 'InvalidAccessKeyId':
            raise HTTPException(
                status_code=500, 
                detail="Invalid S3 access credentials. Please check tenant ID and access key."
            )
        elif error_code == 'AccessDenied':
            raise HTTPException(
                status_code=500,
                detail="Access denied to S3 bucket. Please check permissions."
            )
        elif error_code == 'NoSuchBucket':
            raise HTTPException(
                status_code=500,
                detail="S3 bucket not found. Please check bucket name."
            )
        else:
            raise HTTPException(
                status_code=500, 
                detail=f"S3 upload failed: {error_message}"
            )
    
    except Exception as e:
        logger.error(f"❌ Unexpected error during S3 upload: {e}")
        raise HTTPException(status_code=500, detail="Internal server error during upload")

async def save_to_local(file_bytes: bytes, filename: str) -> str:
    """Save file locally and return public URL"""
    try:
        unique_filename = f"{uuid.uuid4().hex[:12]}.webp"
        local_path = os.path.join(LOCAL_UPLOAD_DIR, unique_filename)
        
        with open(local_path, "wb") as f:
            f.write(file_bytes)
        
        public_url = f"{API_BASE_URL.replace('/hrmsapi', '')}/static/logos/{unique_filename}"
        logger.info(f"✅ Logo saved locally: {public_url}")
        return public_url
        
    except Exception as e:
        logger.error(f"❌ Local file save failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to save image locally")

async def handle_logo_upload(file: UploadFile, tenant_id: str) -> dict:
    """Process and upload logo file with tenant context"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    try:
        contents = await file.read()
        validate_image_file(contents, file.filename)
        processed_bytes, content_type = compress_and_convert_image(contents)
        
        if USE_S3 and s3_client:
            logo_url = await upload_to_s3(processed_bytes, file.filename, tenant_id)
            storage_type = "s3"
        else:
            logo_url = await save_to_local(processed_bytes, file.filename)
            storage_type = "local"
        
        return {
            "logo_url": logo_url,
            "filename": file.filename,
            "storage_type": storage_type,
            "content_type": content_type
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Logo upload processing failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to process logo upload")

async def delete_old_logo(logo_url: str, tenant_id: str) -> None:
    """Delete old logo file from storage"""
    if not logo_url:
        return
    
    try:
        if USE_S3 and s3_client and S3_ENDPOINT_URL in logo_url:
            key = logo_url.replace(f"{S3_ENDPOINT_URL}/{S3_BUCKET_NAME}/", "")
            s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=key)
            logger.info(f"🗑️ Deleted old S3 logo: {key}")
            
        elif logo_url.startswith(f"{API_BASE_URL.replace('/hrmsapi', '')}/static/logos/"):
            filename = logo_url.replace(f"{API_BASE_URL.replace('/hrmsapi', '')}/static/logos/", "")
            local_path = os.path.join(LOCAL_UPLOAD_DIR, filename)
            if os.path.exists(local_path):
                os.remove(local_path)
                logger.info(f"🗑️ Deleted old local logo: {filename}")
    except Exception as e:
        logger.warning(f"⚠️ Failed to delete old logo {logo_url}: {e}")

@router.get("/domain-from-email", response_model=OrganizationResponse)
async def get_domain_from_email(email: str = Query(...)):
    """
    Find the organization associated with a user's email.
    Looks up trial user → extracts domain → checks organization collection.
    """
    logger.info(f"🔍 Domain lookup request for email: {email}")

    # Basic validation
    if not email:
        logger.warning("❌ Email parameter missing")
        raise HTTPException(status_code=400, detail="Email is required")

    try:
        # 1️⃣ Find the user in the trial collection
        trial_coll = trial_collection()
        trial_user = await trial_coll.find_one({"email": email})

        if not trial_user:
            logger.warning(f"❌ No trial user found for email: {email}")
            raise HTTPException(status_code=404, detail="")

        domain_id = trial_user.get("domain_id")
        if not domain_id:
            logger.warning(f"⚠️ Trial user does not have a domain_id: {email}")
            raise HTTPException(status_code=400, detail="User does not have a domain assigned")

        logger.info(f"✅ Trial user found — domain_id: {domain_id}")

        # 2️⃣ Check if an organization exists
        org_coll = get_organization_collection()
        existing_org = await org_coll.find_one(
            {
                "$or": [
                    {"domain_id": domain_id},
                    {"email": email}
                ]
            }
        )

        if not existing_org:
            logger.info(f"❌ No organization found for domain_id: {domain_id}")
            raise HTTPException(status_code=404, detail="Organization not found")

        logger.info(f"🏢 Organization found: {existing_org.get('_id')}")

        # Convert MongoDB document to response model
        return OrganizationResponse(
            id=str(existing_org.get("_id")),
            name=existing_org.get("name"),
            email=existing_org.get("email"),
            domain_id=existing_org.get("domain_id"),
            logo_url=existing_org.get("logo_url"),
            created_at=existing_org.get("created_at"),
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("🔥 Unexpected error in domain-from-email endpoint")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================
# Industry List + Defaults Endpoint
# ============================
@router.get("/all-defaults", response_model=dict)
async def get_all_defaults():
    """Return default designations and full list of industry types."""
    designations = ["CEO", "COO", "CFO", "CTO", "HR", "Admin", "Manager"]

    industries = [
        "Information Technology", "Software Development", "SaaS (Software as a Service)", "Cloud Computing",
        "PaaS (Platform as a Service)", "IaaS (Infrastructure as a Service)", "IT Consulting & Services",
        "Managed IT Services", "System Integration", "Artificial Intelligence / Machine Learning",
        "Data Analytics / Big Data", "Cybersecurity & Information Security", "DevOps & Cloud Infrastructure",
        "Quality Assurance / Software Testing", "IT Infrastructure & Networking", "Database Management & Services",
        "Enterprise Software (ERP / CRM / HRM)", "Blockchain & Cryptocurrency", "Internet of Things (IoT)",
        "Augmented Reality (AR) / Virtual Reality (VR)", "Robotics & Industrial Automation", "Gaming & Interactive Media",
        "Mobile Application Development", "Web Development & Digital Services", "Business Process Outsourcing (BPO)",
        "Knowledge Process Outsourcing (KPO)", "IT Enabled Services (ITES)", "Technical Support Services",
        "Customer Service / Call Center", "Consulting Services", "Management Consulting", "Human Resources & Recruitment",
        "Accounting & Auditing", "Legal Services", "Marketing & Advertising", "Public Relations", "Market Research",
        "Banking & Financial Services", "Investment Banking", "Insurance", "Fintech", "Asset Management",
        "Private Equity / Venture Capital", "Accounting Services", "Payment Processing", "Manufacturing",
        "Automotive Manufacturing", "Electronics Manufacturing", "Aerospace & Defense", "Chemical Manufacturing",
        "Food & Beverage Manufacturing", "Textile & Apparel Manufacturing", "Pharmaceutical Manufacturing",
        "Industrial Equipment & Machinery", "Construction Materials", "Retail", "E-commerce",
        "FMCG (Fast Moving Consumer Goods)", "Wholesale & Distribution", "Consumer Electronics", "Fashion & Apparel",
        "Jewelry & Luxury Goods", "Furniture & Home Decor", "Sporting Goods", "Healthcare Services",
        "Hospitals & Medical Centers", "Pharmaceuticals", "Biotechnology", "Medical Devices",
        "Diagnostics & Laboratory Services", "Telemedicine / Digital Health", "Health Insurance", "Veterinary Services",
        "Education", "Higher Education / Universities", "K-12 Education", "E-learning / EdTech",
        "Professional Training & Coaching", "Corporate Training", "Language Schools", "Real Estate",
        "Real Estate Development", "Property Management", "Construction", "Architecture & Design",
        "Civil Engineering", "Interior Design", "Energy & Utilities", "Oil & Gas", "Renewable Energy",
        "Solar Energy", "Wind Energy", "Mining & Metals", "Environmental Services", "Waste Management & Recycling",
        "Transportation & Logistics", "Shipping & Freight", "Airlines & Aviation", "Railway", "Courier & Delivery Services",
        "Warehousing & Storage", "Supply Chain Management", "Hospitality", "Hotels & Resorts", "Restaurants & Food Services",
        "Travel & Tourism", "Event Management", "Catering Services", "Telecommunications", "Media & Entertainment",
        "Broadcasting (TV / Radio)", "Film & Video Production", "Music & Audio Production", "Publishing",
        "Printing & Packaging", "Social Media & Content Creation", "Influencer Marketing", "Agriculture",
        "Agribusiness", "Food Processing", "Dairy Products", "Fisheries & Aquaculture", "Forestry & Logging",
        "Government / Public Sector", "Defense & Military", "Non-Profit Organization (NGO)", "Charitable Organization",
        "International Development", "Political Organization", "Security Services", "Facility Management",
        "Cleaning Services", "Personal Services", "Beauty & Wellness", "Fitness & Sports", "Photography & Videography",
        "Translation & Localization", "Cannabis Industry", "Space Technology", "Nanotechnology", "Quantum Computing",
        "3D Printing / Additive Manufacturing", "Other"
    ]

    return {
        "designations": sorted(designations),
        "industries": sorted(industries)
    }

# ============================
# Main Endpoint: Save Organization
# ============================
@router.post("/save", response_model=OrganizationResponse)
async def save_organization(
    request: Request,
    domain_id: str = Form(...),
    email: str = Form(...),
    organization_data: str = Form(...),
    logo: Optional[UploadFile] = File(None)
):
    logger.info("="*60)
    logger.info("💾 ORGANIZATION SAVE REQUEST")
    logger.info(f"  📧 Email: {email}")
    logger.info(f"  🔑 Domain ID: {domain_id}")
    logger.info(f"  📄 Has Logo: {bool(logo and logo.filename)}")
    logger.info("="*60)

    # Validate domain_id
    if not domain_id or domain_id == "auto":
        logger.warning("⚠️ Domain ID is 'auto' or missing, fetching from trial...")
        trial_coll = trial_collection()
        trial_user = await trial_coll.find_one({"email": email})
        
        if trial_user and trial_user.get("domain_id"):
            domain_id = trial_user["domain_id"]
            logger.info(f"✅ Retrieved domain_id from trial: {domain_id}")
        else:
            logger.error("❌ No domain_id found in trial collection")
            raise HTTPException(
                status_code=400, 
                detail="Domain ID is required. Please ensure you've completed trial signup."
            )
    
    # Parse organization data
    try:
        org_dict = json.loads(organization_data)
        logger.info(f"✅ Parsed organization data: {list(org_dict.keys())}")
        
        if not isinstance(org_dict, dict) or "organization_name" not in org_dict:
            raise HTTPException(status_code=400, detail="Invalid or missing organization_name")
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON decode error: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON in organization_data")

    # Check if organization exists
    collection: Collection = get_organization_collection()
    existing = await collection.find_one({
        "$or": [
            {"domain_id": domain_id, "email": email}, 
            {"email": email}
        ]
    })
    
    if existing:
        logger.info(f"📝 Updating existing organization: {existing.get('_id')}")
    else:
        logger.info("🆕 Creating new organization")

    now = datetime.utcnow()
    org_data = {
        **org_dict,
        "domain_id": domain_id,
        "email": email,
        "updated_at": now
    }

    # Handle logo upload
    logo_info = None
    if logo and logo.filename:
        try:
            logger.info(f"📸 Processing logo: {logo.filename}")
            logo_info = await handle_logo_upload(logo, S3_TENANT_ID)
            
            org_data["logo_url"] = logo_info["logo_url"]
            org_data["logo_filename"] = logo_info["filename"]
            org_data["logo_storage_type"] = logo_info["storage_type"]
            org_data["logo_content_type"] = logo_info["content_type"]
            
            logger.info(f"✅ Logo uploaded: {logo_info['logo_url']}")
            
            # Delete old logo if it exists
            if existing and existing.get("logo_url") and existing["logo_url"] != logo_info["logo_url"]:
                await delete_old_logo(existing["logo_url"], S3_TENANT_ID)
                logger.info("🗑️ Old logo deleted")
                
        except Exception as e:
            logger.error(f"❌ Logo upload failed: {e}")
            raise HTTPException(status_code=500, detail="Failed to process logo upload")
    else:
        # Keep existing logo
        if existing and existing.get("logo_url"):
            org_data["logo_url"] = existing["logo_url"]
            org_data["logo_filename"] = existing.get("logo_filename")
            org_data["logo_storage_type"] = existing.get("logo_storage_type", "local")
            logger.info("ℹ️ Keeping existing logo")

    # Save to MongoDB
    try:
        if existing:
            logger.info(f"💾 Updating MongoDB document: {existing['_id']}")
            await collection.update_one({"_id": existing["_id"]}, {"$set": org_data})
            org_data["id"] = str(existing["_id"])
            org_data["created_at"] = existing.get("created_at", now)
        else:
            logger.info("💾 Inserting new MongoDB document")
            org_data["created_at"] = now
            result = await collection.insert_one(org_data)
            org_data["id"] = str(result.inserted_id)

        logger.info("="*60)
        logger.info(f"✅ ORGANIZATION SAVED SUCCESSFULLY")
        logger.info(f"  🆔 ID: {org_data['id']}")
        logger.info(f"  📧 Email: {email}")
        logger.info(f"  🔑 Domain: {domain_id}")
        logger.info("="*60)
        
        return OrganizationResponse(**org_data)
        
    except Exception as e:
        logger.error("="*60)
        logger.error(f"❌ DATABASE SAVE FAILED")
        logger.error(f"  Error: {str(e)}")
        logger.error(f"  Type: {type(e).__name__}")
        logger.error("="*60)
        
        # Clean up uploaded logo if database save failed
        if logo_info:
            await delete_old_logo(logo_info["logo_url"], S3_TENANT_ID)
            logger.info("🧹 Cleaned up uploaded logo after DB failure")
        
        raise HTTPException(status_code=500, detail=f"Failed to save organization: {str(e)}")

# ============================
# Other Endpoints
# ============================
@router.patch("/{domain_id}/{email}", response_model=OrganizationResponse)
async def patch_organization(domain_id: str, email: str, payload: OrganizationBase):
    collection = get_organization_collection()
    existing = await collection.find_one({"domain_id": domain_id, "email": email})
    if not existing:
        raise HTTPException(status_code=404, detail="")
    
    update_data = {k: v for k, v in payload.dict(exclude_unset=True).items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    
    await collection.update_one({"_id": existing["_id"]}, {"$set": update_data})
    updated = await collection.find_one({"_id": existing["_id"]})
    updated["id"] = str(updated["_id"])
    
    logger.info(f"✅ Updated organization data: {updated['id']}")
    return OrganizationResponse(**updated)

@router.get("/", response_model=list[OrganizationResponse])
async def get_all_organizations():
    collection = get_organization_collection()
    data = await collection.find().to_list(length=100)
    organizations = []
    for item in data:
        item["id"] = str(item["_id"])
        organizations.append(OrganizationResponse(**item))
    
    logger.info(f"📊 Returning all organizations: {len(organizations)} found")
    return organizations

@router.get("/{domain_id}/{email}", response_model=OrganizationResponse)
async def get_organization_by_domain_and_email(domain_id: str, email: str):
    """
    Get organization by domain_id and email
    This endpoint is called by the frontend to check if organization exists
    """
    logger.info(f"🔍 Fetching organization - Domain: {domain_id}, Email: {email}")
    
    collection = get_organization_collection()
    org = await collection.find_one({
        "$or": [
            {"domain_id": domain_id, "email": email},
            {"email": email}
        ]
    })
    
    if not org:
        logger.warning(f"❌  - Domain: {domain_id}, Email: {email}")
        raise HTTPException(status_code=404, detail="")
    
    org["id"] = str(org["_id"])
    logger.info(f"✅ Organization found: {org['id']}")
    return OrganizationResponse(**org)

@router.get("/health")
async def health_check():
    """Health check endpoint for debugging"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "organization-api",
        "endpoints": {
            "domain-from-email": "/hrmsapi/organization/domain-from-email",
            "save": "/hrmsapi/organization/save",
            "all-defaults": "/hrmsapi/organization/all-defaults"
        }
    }

@router.get("/test")
async def test_endpoint():
    """Simple test endpoint to verify router is working"""
    return {
        "status": "working",
        "endpoint": "organization-router",
        "timestamp": datetime.utcnow().isoformat()
    }