#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\tenant\routes.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from config import mongo_client
from tenant.utils import make_tenant_db_name
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

class TenantInitRequest(BaseModel):
    domain_id: str
    admin_email: str

@router.post("/init")
def init_tenant(req: TenantInitRequest):
    try:
        master_db = mongo_client["test_db"]
        trial_col = master_db["trial_signups"]
        org_col = master_db["organization"]

        # 🔍 trial_signups-லிருந்து எடு
        trial_user = trial_col.find_one({"domain_id": req.domain_id})

        if not trial_user:
            raise HTTPException(status_code=404, detail="Signup record not found")

        if not trial_user.get("email_verified", False):
            raise HTTPException(
                status_code=403,
                detail="Email not verified. Tenant DB cannot be created."
            )

        # 🌐 domain எடு
        domain = trial_user.get("domain")
        if not domain:
            email = trial_user.get("email", "")
            if "@" in email:
                domain = email.split("@")[1]

        if not domain:
            raise HTTPException(status_code=400, detail="Domain not found")

        tenant_db_name = make_tenant_db_name(domain)
        tenant_db = mongo_client[tenant_db_name]

        # ✅ Already exists check
        existing_collections = tenant_db.list_collection_names()
        if "employees" in existing_collections:
            logger.info(f"Tenant DB already initialized: {tenant_db_name}")
            return {"success": True, "tenant_db": tenant_db_name, "already_exists": True}

        # 🗄️ Create collections
        required_collections = [
            "employees",
            "roles",
            "departments",
            "designations",
            "attendance",
            "leave_requests",
            "assets"
        ]

        for col in required_collections:
            tenant_db[col].insert_one({"_init": True})
            tenant_db[col].delete_one({"_init": True})

        # 📌 Indexes
        try:
            tenant_db["employees"].create_index("employee_id", unique=True)
        except Exception as e:
            logger.warning(f"Index failed employees.employee_id: {e}")

        try:
            tenant_db["roles"].create_index("role_name", unique=True)
        except Exception as e:
            logger.warning(f"Index failed roles.role_name: {e}")

        # 📝 organization collection update (இருந்தால் மட்டும்)
        org = org_col.find_one({"domain_id": req.domain_id})
        if org:
            org_col.update_one(
                {"domain_id": req.domain_id},
                {"$set": {"tenant_db": tenant_db_name, "setup_completed": True}}
            )

        logger.info(f"✅ Tenant DB created: {tenant_db_name}")
        return {"success": True, "tenant_db": tenant_db_name}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=f"Tenant init failed: {str(e)}")