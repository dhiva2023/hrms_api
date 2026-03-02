#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\tenant\__init__.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from config import mongo_client
from tenant.utils import make_tenant_db_name
from datetime import datetime
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

class TenantInitRequest(BaseModel):
    domain_id: str
    admin_email: str

@router.post("/init")
def init_tenant(req: TenantInitRequest):
    try:
        logger.info(f"🚀 Tenant init started for domain_id: {req.domain_id}")
        
        master_db = mongo_client["test_db"]
        org_col = master_db["organization"]
        trial_col = master_db["trial_signups"]

        # 🔍 Find organization
        org = org_col.find_one({"domain_id": req.domain_id})
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")

        # 🔍 CHECK EMAIL VERIFIED
        trial_user = trial_col.find_one({"domain_id": req.domain_id})
        if not trial_user:
            raise HTTPException(status_code=404, detail="Signup record not found")

        if not trial_user.get("email_verified", False):
            raise HTTPException(
                status_code=400,
                detail="Email not verified yet. Tenant DB cannot be created."
            )

        # 🌐 Get domain
        email = org.get("email") or org.get("contact_email") or req.admin_email or ""
        domain = org.get("domain")

        if not domain and "@" in email:
            domain = email.split("@")[1]

        if not domain:
            raise HTTPException(status_code=400, detail="Domain not found")

        # 🗄️ Create tenant DB name
        tenant_db_name = make_tenant_db_name(domain)
        tenant_db = mongo_client[tenant_db_name]

        # ⭐ ONLY CREATE DATABASE (no collections)
        tenant_db["__init__"].insert_one({
            "created_at": datetime.utcnow(),
            "domain": domain
        })

        logger.info(f"✅ Domain database created: {tenant_db_name}")

        # 📝 Update master organization
        org_col.update_one(
            {"domain_id": req.domain_id},
            {"$set": {
                "tenant_db": tenant_db_name,
                "setup_completed": True
            }}
        )

        return {
            "success": True,
            "tenant_db": tenant_db_name,
            "domain": domain
        }

    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))