# C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\selfservice\forms\routes.py

from fastapi import APIRouter, HTTPException, Query, Depends, Request
from fastapi.responses import Response
from typing import Optional, List
from datetime import datetime
from bson import ObjectId
import csv
import io
import traceback

from motor.motor_asyncio import AsyncIOMotorClient
from fastapi.security import HTTPBearer

from .models import TemplateCreate, BulkApproveRequest
from .utils import form_to_dict, template_to_dict, calculate_progress, is_overdue

router = APIRouter()

# =========================================================
# SHARED MONGO CLIENT
# =========================================================
MONGO_URI = "mongodb+srv://admin:3Kdp4Vb85XUqKB4w@cluster0.wlpvoho.mongodb.net/"
_mongo_client = AsyncIOMotorClient(MONGO_URI)
MAIN_DB_NAME = "test_db"
_main_db = _mongo_client[MAIN_DB_NAME]
TRIAL_DB_NAME = "trial_signups"
_SIGNUP_DB = _mongo_client[MAIN_DB_NAME][TRIAL_DB_NAME]


async def get_tenant_db(request: Request):
    _main_db = _mongo_client[request.state.tenant]
    return _main_db
# =========================================================
# TENANT DB RESOLVER
# =========================================================
# async def get_tenant_db(request: Request):
#     try:
#         origin = request.headers.get("origin", "")
#         host   = request.headers.get("host", "")

#         domain = origin.replace("https://", "").replace("http://", "").split("/")[0]
#         if not domain or domain.startswith("localhost") or (domain and domain[0].isdigit()):
#             domain = host.split(":")[0]

#         print(f"[TenantDB] Resolving domain: '{domain}'")

#         # connections collection lookup
#         conn_doc = None
#         try:
#             _main_db = _mongo_client[request.state.tenant]
#             conn_doc = await _main_db.connections.find_one({
#                 "$or": [
#                     {"domain": domain},
#                     {"domain": {"$regex": domain, "$options": "i"}},
#                     {"subdomain": domain},
#                     {"company_domain": domain},
#                 ]
#             })
#         except Exception as e:
#             print(f"[TenantDB] connections lookup error: {e}")

#         # fallback: first document
#         if not conn_doc:
#             print(f"[TenantDB] No match for '{domain}'. Trying first connection...")
#             try:
#                 conn_doc = await _main_db.connections.find_one({})
#             except Exception as e:
#                 print(f"[TenantDB] First connection fetch error: {e}")

#         # connections-ல் எதுவும் இல்லை → MAIN_DB use பண்ணும்
#         if not conn_doc:
#             print(f"[TenantDB] No connections found. Falling back to MAIN_DB: {MAIN_DB_NAME}")
#             return _mongo_client[MAIN_DB_NAME]

#         # connections document keys log பண்ணும் (debug)
#         safe_doc = {k: v for k, v in conn_doc.items() if k != "_id"}
#         print(f"[TenantDB] Connection doc keys: {list(safe_doc.keys())}")

#         # db_name field எடுக்கும்
#         db_name = (
#             conn_doc.get("db_name") or
#             conn_doc.get("database") or
#             conn_doc.get("database_name") or
#             conn_doc.get("dbName") or
#             conn_doc.get("organization_db") or
#             conn_doc.get("dbname")
#         )

#         # 🔥 dynamic tenant DB fallback
#         if not db_name:
#             db_name = f"Tenant__{domain}"

#         print(f"[TenantDB] '{domain}' → DB '{db_name}'")

#         return _mongo_client[db_name]

#     except Exception as e:
#         print(f"[TenantDB] CRITICAL ERROR: {traceback.format_exc()}")
#         # Never crash — always return a usable DB
#         return _mongo_client[MAIN_DB_NAME]


# =========================================================
# AUTH
# =========================================================
security = HTTPBearer()

async def get_current_user(request: Request):
    return {"name": "Admin User", "employeeId": "EMP001", "department": "HR"}


# =========================================================
# GET FORMS
# =========================================================
@router.get("")
async def get_forms(
    request: Request,
    page: int = Query(1),
    limit: int = Query(10),
    status: Optional[str] = None,
    category: Optional[str] = None,
    department: Optional[str] = None,
    search: Optional[str] = None,
    sortBy: str = "dueDate",
    sortOrder: str = "asc",
    db=Depends(get_tenant_db),
):
    query = {}
    if status and status != "All":
        query["status"] = status
    if category and category != "All":
        query["category"] = category
    if department and department != "All":
        query["department"] = department
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"employeeName": {"$regex": search, "$options": "i"}},
            {"department": {"$regex": search, "$options": "i"}},
        ]

    sort_direction = 1 if sortOrder == "asc" else -1
    totalCount = await db.forms.count_documents(query)
    cursor = db.forms.find(query).sort(sortBy, sort_direction).skip((page - 1) * limit).limit(limit)

    forms = []
    async for doc in cursor:
        doc["progress"] = calculate_progress(doc)
        doc["isOverdue"] = is_overdue(doc.get("dueDate"))
        forms.append(form_to_dict(doc))

    return {
        "forms": forms,
        "totalPages": (totalCount + limit - 1) // limit,
        "totalCount": totalCount,
    }


# =========================================================
# GET TEMPLATES
# =========================================================
@router.get("/get-templates")
async def get_templates(
    request: Request,
    category: Optional[str] = None,
    search: Optional[str] = None,
    db=Depends(get_tenant_db),
):
    query = {}
    if category and category != "All":
        query["category"] = category
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}},
        ]

    cursor = db.form_templates.find(query).sort("createdAt", -1)
    templates = []
    async for doc in cursor:
        total = await db.forms.count_documents({"formTemplateId": str(doc["_id"])})
        doc["totalSubmissions"] = total
        templates.append(template_to_dict(doc))

    return {"templates": templates}


# =========================================================
# CREATE TEMPLATE
# =========================================================
@router.post("/templates/{domain_id}")
async def create_template(
    domain_id: str,
    payload: TemplateCreate,
    request: Request,
    db=Depends(get_tenant_db),
    current_user=Depends(get_current_user),
):
    # 🔹 Step 1 — fetch domain object
    domain_obj = await _SIGNUP_DB.find_one({"domain_id": domain_id})
    if not domain_obj:
        raise HTTPException(status_code=404, detail="Domain not found")

    # 🔹 Step 2 — get domain name and build prefixed DB name
    domain_name = domain_obj['domain']  # e.g. "ngxcorp_com"
    safe_domain = domain_name.replace(".", "_").replace("-", "_")  # → "ngxcorp_com"
    tenant_db_name = f"tenant__{safe_domain}"

    # 🔹 Step 3 — get or create the tenant DB with "forms" collection
    tenant_db = _mongo_client[tenant_db_name]  # MongoDB creates DB lazily on first write
    collection = tenant_db["form_templates"]

    now = datetime.utcnow()
    doc = {
        "name": payload.name,
        "category": payload.category,
        "description": payload.description,
        "requiresApproval": payload.requiresApproval,
        "mandatorySubmission": payload.mandatorySubmission,
        "defaultDueDays": payload.defaultDueDays,
        "fields": [f.dict() for f in payload.fields],
        "createdBy": current_user["name"],
        "createdByEmployeeId": current_user["employeeId"],
        "isActive": True,
        "createdAt": now,
        "updatedAt": now,
    }
    result = await collection.insert_one(doc)
    return {
        "message": "Template created successfully",
        "db": tenant_db_name,
        "collection": "forms",
        "id": str(result.inserted_id),
    }
# =========================================================
# BULK APPROVE
# =========================================================
@router.post("/bulk-approve")
async def bulk_approve(
    payload: BulkApproveRequest,
    request: Request,
    db=Depends(get_tenant_db),
    current_user=Depends(get_current_user),
):
    if not payload.formIds:
        raise HTTPException(status_code=400, detail="No form IDs provided")

    object_ids = [ObjectId(fid) for fid in payload.formIds]
    result = await db.forms.update_many(
        {"_id": {"$in": object_ids}},
        {"$set": {
            "status": "Approved",
            "reviewer": current_user["name"],
            "reviewerNotes": "Approved by HR",
            "submittedDate": datetime.utcnow().isoformat(),
            "updatedAt": datetime.utcnow(),
        }},
    )
    return {"message": f"{result.modified_count} forms approved successfully"}


# =========================================================
# EXPORT CSV
# =========================================================
@router.get("/export")
async def export_forms(
    request: Request,
    status: Optional[str] = None,
    category: Optional[str] = None,
    department: Optional[str] = None,
    search: Optional[str] = None,
    db=Depends(get_tenant_db),
):
    query = {}
    if status and status != "All":
        query["status"] = status
    if category and category != "All":
        query["category"] = category
    if department and department != "All":
        query["department"] = department
    if search:
        query["name"] = {"$regex": search, "$options": "i"}

    cursor = db.forms.find(query)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Name", "Employee", "Department", "Status", "Due Date", "Progress"])
    async for doc in cursor:
        writer.writerow([doc.get("name"), doc.get("employeeName"), doc.get("department"),
                         doc.get("status"), doc.get("dueDate"), doc.get("progress", 0)])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=forms-export.csv"},
    )


# =========================================================
# DEBUG ENDPOINT — connections structure பாக்க
# Browser: http://192.168.1.119:7000/hrmsapi/admin/forms/debug-db
# =========================================================
@router.get("/debug-db", tags=["Debug"])
async def debug_db(request: Request):
    try:
        docs = []
        cursor = _main_db.connections.find({}).limit(3)
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            docs.append(doc)
        return {
            "main_db": MAIN_DB_NAME,
            "connections_count": len(docs),
            "sample": docs,
            "instruction": "db_name field எந்த key-ல் இருக்குன்னு பாருங்கள்"
        }
    except Exception as e:
        return {"error": str(e), "traceback": traceback.format_exc()}