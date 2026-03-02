import json
import os
import io
from pathlib import Path
from typing import Optional
import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Request, UploadFile, File, Form , Body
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
# S3 Configuration (Contabo) - UPDATED TO MATCH WORKING WEBLOGO
# ============================
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "c1735a833c0b52f1e98ae80eb24c2a46")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "cd1f9de28cdb2fe3bac50f2aa2797f1c")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "yenerp1")
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "https://sin1.contabostorage.com")
S3_TENANT_ID = os.getenv("S3_TENANT_ID", "c165fc5d31cc478399748a550bc96fd3")
S3_UPLOAD_DIR = "hrms/logos"

# Initialize S3 - USING WORKING CONFIGURATION FROM WEBLOGO
s3_client = None
S3_AVAILABLE = False

if not S3_ACCESS_KEY or not S3_SECRET_KEY:
    logger.warning(f"⚠️ S3 not configured - Missing access/secret key")
else:
    try:
        # IMPORTANT: Using the EXACT same configuration as working weblogo code
        # KEY CHANGES:
        # 1. signature_version='s3' (not 's3v4')
        # 2. aws_access_key_id=S3_ACCESS_KEY (not tenant:access_key)
        # 3. No S3_TENANT_ID in the access key
        
        logger.info("🔧 Initializing S3 with working weblogo configuration")
        logger.info(f"   Endpoint: {S3_ENDPOINT_URL}")
        logger.info(f"   Bucket: {S3_BUCKET_NAME}")
        logger.info(f"   Access Key (first 10): {S3_ACCESS_KEY[:10]}...")
        logger.info(f"   Using signature_version: s3 (not s3v4)")
        
        s3_client = boto3.client(
            's3',
            endpoint_url=S3_ENDPOINT_URL,
            aws_access_key_id=S3_ACCESS_KEY,  # CHANGED: Using just access_key, NOT tenant:access_key
            aws_secret_access_key=S3_SECRET_KEY,
            config=Config(
                signature_version='s3',  # CHANGED: 's3' instead of 's3v4'
                s3={'addressing_style': 'path'},
                connect_timeout=30,
                read_timeout=30,  # Reduced from 60 to match weblogo
            )
        )
        
        # Test connection - simpler test like weblogo
        try:
            s3_client.list_buckets()
            S3_AVAILABLE = True
            logger.info("✅ S3 storage connected successfully (using working weblogo config)")
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            logger.warning(f"⚠️ S3 test returned {error_code}")
            # Still mark as available - upload might work
            S3_AVAILABLE = True
        
    except Exception as e:
        logger.error(f"❌ S3 initialization failed: {str(e)}")
        S3_AVAILABLE = False
        s3_client = None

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
# UPDATED Upload Function to Match Working WebLogo
# ============================
async def upload_to_s3(file_bytes: bytes, filename: str, tenant_id: str) -> str:
    """Upload file to Contabo S3 - UPDATED to match working weblogo"""
    if not s3_client:
        raise HTTPException(status_code=500, detail="S3 client not initialized")
    
    try:
        unique_filename = f"{uuid.uuid4().hex[:12]}.webp"
        key = f"{S3_UPLOAD_DIR}/{unique_filename}"
        
        logger.info(f"📤 Uploading to S3: {key}")
        logger.info(f"   Using signature_version: s3")
        logger.info(f"   Using access_key directly (no tenant prefix)")
        
        # UPDATED: Use EXACT same parameters as working weblogo
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=key,
            Body=file_bytes,
            ACL='public-read',
            ContentType='image/webp'
        )
        
        # UPDATED: Use same URL format as weblogo
        public_url = f"{S3_ENDPOINT_URL}/{tenant_id}:{S3_BUCKET_NAME}/{key}"
        logger.info(f"✅ Logo uploaded: {public_url}")
        return public_url

    except ClientError as e:
        error_code = e.response.get('Error', {}).get('Code', 'Unknown')
        error_msg = e.response.get('Error', {}).get('Message', str(e))
        logger.error(f"❌ S3 upload failed: {error_code} - {error_msg}")
        
        if error_code == 'InvalidAccessKeyId':
            logger.error("   Authentication failed - using access_key directly")
            raise HTTPException(
                status_code=500, 
                detail="S3 authentication failed. Using access_key directly (not tenant:access_key format)."
            )
        elif error_code == 'SignatureDoesNotMatch':
            logger.error("   Signature mismatch - check secret key")
            raise HTTPException(
                status_code=500,
                detail="S3 signature mismatch. Check your S3_SECRET_KEY."
            )
        else:
            raise HTTPException(status_code=500, detail=f"S3 upload failed: {error_msg}")
    
    except Exception as e:
        logger.error(f"❌ Upload error: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

async def handle_logo_upload(file: UploadFile, tenant_id: str) -> dict:
    """Process and upload logo file to S3"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    try:
        # Read file contents
        logger.info(f"📖 Reading file: {file.filename}")
        contents = await file.read()
        logger.info(f"✅ File read successfully: {len(contents)} bytes")
        
        # Validate image
        logger.info("🔍 Validating image file...")
        validate_image_file(contents, file.filename)
        logger.info("✅ Image validation passed")
        
        # Process image
        logger.info("🎨 Processing image (compress & convert to WebP)...")
        processed_bytes, content_type = compress_and_convert_image(contents)
        logger.info(f"✅ Image processed: {len(processed_bytes)} bytes ({content_type})")
        
        # Upload to S3
        logger.info(f"☁️ Uploading to S3...")
        logger.info(f"   Config: signature_version='s3', access_key only")
        logo_url = await upload_to_s3(processed_bytes, file.filename, tenant_id)
        logger.info(f"✅ Upload complete: {logo_url}")
        
        return {
            "logo_url": logo_url,
            "filename": file.filename,
            "storage_type": "s3",
            "content_type": content_type
        }
        
    except HTTPException as he:
        logger.error(f"❌ HTTPException during logo upload: {he.detail}")
        raise
    except Exception as e:
        logger.error(f"❌ Logo upload processing failed: {type(e).__name__}: {str(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Failed to process logo upload: {str(e)}")

async def delete_old_logo(logo_url: str, tenant_id: str) -> None:
    """Delete old logo file from S3 storage"""
    if not logo_url or not S3_AVAILABLE or not s3_client:
        return
    
    try:
        if S3_ENDPOINT_URL in logo_url:
            # Extract key from URL
            key = logo_url.replace(f"{S3_ENDPOINT_URL}/{S3_BUCKET_NAME}/", "")
            
            # Use simpler delete like weblogo
            s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=key)
            logger.info(f"🗑️ Deleted old S3 logo: {key}")
    except Exception as e:
        logger.warning(f"⚠️ Failed to delete old logo {logo_url}: {e}")

# ============================
# NEW: Tab State Management Endpoints
# ============================

@router.get("/tab-state")
async def get_tab_state(
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """
    Get tab navigation state (completed and skipped tabs) for a user.
    This replaces localStorage for tab state management.
    """
    logger.info(f"📥 Fetching tab state for email: {email}, domain: {domain_id}")
    
    try:
        collection = get_organization_collection()
        org = await collection.find_one({
            "email": email,
            "domain_id": domain_id
        })
        
        if not org:
            logger.info(f"ℹ️ No organization found - returning default tab state")
            return {
                "completed_tabs": [],
                "skipped_tabs": [],
                "message": "No saved tab state found"
            }
        
        completed_tabs = org.get("setup_completed_tabs", [])
        skipped_tabs = org.get("setup_skipped_tabs", [])
        
        logger.info(f"✅ Tab state retrieved: completed={len(completed_tabs)}, skipped={len(skipped_tabs)}")
        
        return {
            "completed_tabs": completed_tabs,
            "skipped_tabs": skipped_tabs,
            "email": email,
            "domain_id": domain_id
        }
        
    except Exception as e:
        logger.error(f"❌ Error fetching tab state: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch tab state: {str(e)}")


@router.post("/tab-state")
async def save_tab_state(
    request: Request,
    payload: dict = Body(...)
):
    """
    Save tab navigation state (completed and skipped tabs) to database.
    This replaces localStorage for persistent tab state management.
    
    Expected payload:
    {
        "email": "user@example.com",
        "domain_id": "domain123",
        "completed_tabs": ["Organization Details", "Policy"],
        "skipped_tabs": ["Locations"]
    }
    """
    logger.info("="*60)
    logger.info("💾 TAB STATE SAVE REQUEST")
    logger.info(f"  📧 Email: {payload.get('email')}")
    logger.info(f"  🔑 Domain: {payload.get('domain_id')}")
    logger.info(f"  ✅ Completed: {payload.get('completed_tabs', [])}")
    logger.info(f"  ⏭️ Skipped: {payload.get('skipped_tabs', [])}")
    logger.info("="*60)
    
    email = payload.get("email")
    domain_id = payload.get("domain_id")
    completed_tabs = payload.get("completed_tabs", [])
    skipped_tabs = payload.get("skipped_tabs", [])
    # FIX: only remove skipped if tab is completed AND was not skipped in this request
    skipped_tabs = [
        tab for tab in skipped_tabs
        if tab not in completed_tabs or tab in payload.get("skipped_tabs", [])
]



    if not email or not domain_id:
        raise HTTPException(
            status_code=400, 
            detail="Email and domain_id are required"
        )
    
    try:
        collection = get_organization_collection()
        
        # Find organization
        org = await collection.find_one({
            "email": email,
            "domain_id": domain_id
        })
        
        if not org:
            # Create a minimal organization entry if it doesn't exist yet
            # (This happens if user is still on first tab)
            logger.info(f"ℹ️ Organization not found - creating minimal entry for tab state")
            result = await collection.insert_one({
                "email": email,
                "domain_id": domain_id,
                "setup_completed_tabs": completed_tabs,
                "setup_skipped_tabs": skipped_tabs,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "organization_name": "",  # Will be filled later
            })
            logger.info(f"✅ Created new organization entry with tab state: {result.inserted_id}")
        else:
            # Update existing organization
            await collection.update_one(
                {"_id": org["_id"]},
                {
                    "$set": {
                        "setup_completed_tabs": completed_tabs,
                        "setup_skipped_tabs": skipped_tabs,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            logger.info(f"✅ Updated tab state for existing organization: {org['_id']}")
        
        logger.info("="*60)
        logger.info(f"✅ TAB STATE SAVED SUCCESSFULLY")
        logger.info(f"  📧 Email: {email}")
        logger.info(f"  🔑 Domain: {domain_id}")
        logger.info(f"  ✅ Completed tabs: {len(completed_tabs)}")
        logger.info(f"  ⏭️ Skipped tabs: {len(skipped_tabs)}")
        logger.info("="*60)
        
        return {
            "status": "success",
            "message": "Tab state saved successfully",
            "email": email,
            "domain_id": domain_id,
            "completed_tabs": completed_tabs,
            "skipped_tabs": skipped_tabs
        }
        
    except Exception as e:
        logger.error("="*60)
        logger.error(f"❌ TAB STATE SAVE FAILED")
        logger.error(f"  Error: {str(e)}")
        logger.error(f"  Type: {type(e).__name__}")
        logger.error("="*60)
        raise HTTPException(status_code=500, detail=f"Failed to save tab state: {str(e)}")


@router.delete("/tab-state")
async def reset_tab_state(
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """
    Reset tab navigation state to initial state.
    Useful when user wants to start over or when organization is deleted.
    """
    logger.info(f"🔄 Resetting tab state for email: {email}, domain: {domain_id}")
    
    try:
        collection = get_organization_collection()
        
        result = await collection.update_one(
            {
                "email": email,
                "domain_id": domain_id
            },
            {
                "$set": {
                    "setup_completed_tabs": [],
                    "setup_skipped_tabs": [],
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        if result.matched_count == 0:
            logger.warning(f"⚠️ No organization found to reset tab state")
            return {
                "status": "not_found",
                "message": "No organization found with given email and domain_id"
            }
        
        logger.info(f"✅ Tab state reset successfully")
        
        return {
            "status": "success",
            "message": "Tab state reset successfully",
            "email": email,
            "domain_id": domain_id
        }
        
    except Exception as e:
        logger.error(f"❌ Error resetting tab state: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to reset tab state: {str(e)}")

# ============================
# NEW: Test endpoints for debugging
# ============================
@router.get("/test-s3-config")
async def test_s3_configuration():
    """Test S3 configuration and return details"""
    return {
        "s3_configured": S3_AVAILABLE,
        "s3_client_exists": s3_client is not None,
        "configuration": {
            "endpoint": S3_ENDPOINT_URL,
            "bucket": S3_BUCKET_NAME,
            "access_key_length": len(S3_ACCESS_KEY) if S3_ACCESS_KEY else 0,
            "secret_key_length": len(S3_SECRET_KEY) if S3_SECRET_KEY else 0,
            "tenant_id": S3_TENANT_ID[:10] + "..." if S3_TENANT_ID else "none",
            "upload_dir": S3_UPLOAD_DIR,
            "signature_version": "s3",
            "addressing_style": "path"
        },
        "notes": [
            "Using access_key directly (not tenant:access_key)",
            "Using signature_version='s3' (not 's3v4')",
            "Matching working weblogo configuration"
        ]
    }

@router.post("/test-s3-upload")
async def test_s3_upload_simple():
    """Test S3 upload with a simple text file"""
    if not S3_AVAILABLE or not s3_client:
        raise HTTPException(status_code=500, detail="S3 not configured")
    
    try:
        test_key = f"test-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}.txt"
        test_content = b"This is a test upload from organization API"
        
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=test_key,
            Body=test_content,
            ContentType='text/plain'
        )
        
        test_url = f"{S3_ENDPOINT_URL}/{S3_BUCKET_NAME}/{test_key}"
        
        return {
            "status": "success",
            "message": "Test upload successful",
            "url": test_url,
            "key": test_key,
            "bucket": S3_BUCKET_NAME
        }
        
    except Exception as e:
        logger.error(f"Test upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")

# ============================
# Existing API Endpoints (with minor updates)
# ============================
@router.get("/domain-from-email", response_model=OrganizationResponse)
async def get_domain_from_email(email: str = Query(...)):
    """
    Find the organization associated with a user's email.
    Looks up trial user → extracts domain → checks organization collection.
    """
    logger.info(f"🔍 Domain lookup request for email: {email}")

    if not email:
        logger.warning("❌ Email parameter missing")
        raise HTTPException(status_code=400, detail="Email is required")

    try:
        # Find the user in the trial collection
        trial_coll = trial_collection()
        trial_user = await trial_coll.find_one({"email": email})

        if not trial_user:
            logger.warning(f"❌ No trial user found for email: {email}")
            raise HTTPException(status_code=404, detail="User not found")

        domain_id = trial_user.get("domain_id")
        if not domain_id:
            logger.warning(f"⚠️ Trial user does not have a domain_id: {email}")
            raise HTTPException(status_code=400, detail="User does not have a domain assigned")

        logger.info(f"✅ Trial user found — domain_id: {domain_id}")

        # Check if an organization exists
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

        return OrganizationResponse(
            id=str(existing_org.get("_id")),
            organization_name=existing_org.get("organization_name", ""),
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

@router.get("/all-defaults", response_model=dict)
async def get_all_defaults():
    """Return default designations and full list of industry types."""
    designations = ["CEO", "COO", "CFO", "CTO", "HR", "Admin", "Manager"]

    industries = [
    ]

    return {
        "designations": sorted(designations),
        "industries": sorted(industries)
    }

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
    logger.info(f"  S3 Available: {S3_AVAILABLE}")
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

    # Handle logo upload to S3
    logo_info = None
    if logo and logo.filename:
        try:
            logger.info(f"📸 Processing logo: {logo.filename} (size: {logo.size if hasattr(logo, 'size') else 'unknown'})")
            
            # Check S3 availability first
            if not S3_AVAILABLE or not s3_client:
                logger.error("❌ S3 is not available - cannot upload logo")
                raise HTTPException(
                    status_code=500, 
                    detail="S3 storage is not configured. Please contact administrator."
                )
            
            logo_info = await handle_logo_upload(logo, S3_TENANT_ID)
            
            org_data["logo_url"] = logo_info["logo_url"]
            org_data["logo_filename"] = logo_info["filename"]
            org_data["logo_storage_type"] = logo_info["storage_type"]
            org_data["logo_content_type"] = logo_info["content_type"]
            
            logger.info(f"✅ Logo uploaded to S3: {logo_info['logo_url']}")
            
            # Delete old logo if it exists
            if existing and existing.get("logo_url") and existing["logo_url"] != logo_info["logo_url"]:
                await delete_old_logo(existing["logo_url"], S3_TENANT_ID)
                logger.info("🗑️ Old logo deleted from S3")
                
        except HTTPException as he:
            logger.error(f"❌ Logo upload HTTPException: {he.detail}")
            raise
        except Exception as e:
            logger.error(f"❌ Logo upload failed with unexpected error: {type(e).__name__}: {str(e)}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            raise HTTPException(status_code=500, detail=f"Failed to process logo: {str(e)}")
    else:
        # Keep existing logo
        if existing and existing.get("logo_url"):
            org_data["logo_url"] = existing["logo_url"]
            org_data["logo_filename"] = existing.get("logo_filename")
            org_data["logo_storage_type"] = existing.get("logo_storage_type", "s3")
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
        if logo_info:
            logger.info(f"  📸 Logo URL: {logo_info['logo_url']}")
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

@router.patch("/{domain_id}/{email}", response_model=OrganizationResponse)
async def patch_organization(domain_id: str, email: str, payload: OrganizationBase):
    collection = get_organization_collection()
    existing = await collection.find_one({"domain_id": domain_id, "email": email})
    if not existing:
        raise HTTPException(status_code=404, detail="Organization not found")
    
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
    logger.info(f"Fetching organization - Domain: {domain_id}, Email: {email}")
    collection = get_organization_collection()
    
    org = await collection.find_one({"domain_id": domain_id, "email": email})
    
    if not org:
        logger.warning(f"Organization not found for {domain_id} / {email}")
        raise HTTPException(status_code=404, detail="Organization not found")
    
    org["id"] = str(org["_id"])
    
    # Ensure all address fields exist
    org.setdefault("address_line1", "")
    org.setdefault("address_line2", "")
    org.setdefault("city", "")
    org.setdefault("stateProvince", "")
    org.setdefault("country", "")
    org.setdefault("countryCode", "")
    org.setdefault("postalCode", "")
    
    logger.info(f"Organization found: {org['id']}")
    return OrganizationResponse(**org)

@router.get("/health")
async def health_check():
    """Health check endpoint for debugging"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "organization-api",
        "s3_available": S3_AVAILABLE,
        "s3_client_exists": s3_client is not None,
        "endpoints": {
            "domain-from-email": "/hrmsapi/organization/domain-from-email",
            "save": "/hrmsapi/organization/save",
            "all-defaults": "/hrmsapi/organization/all-defaults",
            "test-s3-config": "/hrmsapi/organization/test-s3-config",
            "test-s3-upload": "/hrmsapi/organization/test-s3-upload"
        }
    }

@router.get("/test")
async def test_endpoint():
    """Simple test endpoint to verify router is working"""
    return {
        "status": "working",
        "endpoint": "organization-router",
        "timestamp": datetime.utcnow().isoformat(),
        "s3_available": S3_AVAILABLE,
        "s3_config": {
            "using_signature_version": "s3",
            "using_access_key_directly": True,
            "matching_weblogo_config": True
        }
    }