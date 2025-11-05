import io
from fastapi import APIRouter, File, HTTPException, Form, Path, Query, UploadFile
from datetime import datetime
import json
import logging
from bson import ObjectId
import pandas as pd

from .models import DepartmentBase, DepartmentResponse
from .utils import get_department_collection

router = APIRouter(prefix="/api/departments", tags=["departments"])
logger = logging.getLogger(__name__)


@router.post("/save", response_model=DepartmentResponse)
async def save_department(
    domain_id: str = Form(...),
    admin_email: str = Form(...),
    department_data: str = Form(...),
):
    if not department_data.strip():
        raise HTTPException(status_code=400, detail="department_data is required")

    try:
        data = json.loads(department_data)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    collection = get_department_collection()
    now = datetime.utcnow()

    
    dept_email = data.get("deptEmail") or data.get("email") or data.get("dept_email")
    if not dept_email:
        raise HTTPException(status_code=400, detail="Department email is required")

    payload = {
        "name": (data.get("name") or "").strip(),
        "head": (data.get("head") or "").strip(),
        "dept_email": dept_email,
        "code": (data.get("code") or "").strip().upper(),
        "parent": data.get("parent"),
        "is_active": data.get("isActive", data.get("is_active", True)),
        "domain_id": domain_id,
        "admin_email": admin_email,
        "updated_at": now,
    }

    
    if not payload["name"]:
        raise HTTPException(status_code=400, detail="Name is required")
    if not payload["head"]:
        raise HTTPException(status_code=400, detail="Head is required")
    if len(payload["code"]) < 2:
        raise HTTPException(status_code=400, detail="Code must be at least 2 characters")

    # --- UPSERT ---
    existing = await collection.find_one({
        "domain_id": domain_id,
        "name": payload["name"]
    })

    if existing:
        await collection.update_one({"_id": existing["_id"]}, {"$set": payload})
        payload["id"] = str(existing["_id"])
        payload["created_at"] = existing.get("created_at", now)
    else:
        payload["created_at"] = now
        result = await collection.insert_one(payload)
        payload["id"] = str(result.inserted_id)

    return payload


@router.patch("/{domain_id}/{admin_email}/{dept_id}", response_model=DepartmentResponse)
async def patch_department(
    domain_id: str = Path(...),
    admin_email: str = Path(...),
    dept_id: str = Path(...),
    payload: DepartmentBase = ...
):
    collection = get_department_collection()
    obj_id = ObjectId(dept_id)

    
    existing = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id
    })

    if not existing:
        raise HTTPException(status_code=404, detail="Department not found")

    update_data = payload.dict(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No updates provided")

    update_data["updated_at"] = datetime.utcnow()

    if "is_active" in update_data:
        state = "activated" if update_data["is_active"] else "deactivated"
        logger.info(f"Department {dept_id} has been {state}.")

    await collection.update_one({"_id": obj_id}, {"$set": update_data})

    updated = await collection.find_one({"_id": obj_id})
    updated["id"] = str(updated["_id"])
    updated["admin_email"] = admin_email  # Inject from path
    return updated


@router.get("/", response_model=list[DepartmentResponse])
async def get_all_departments(
    domain_id: str,
    admin_email: str
):
    collection = get_department_collection()
    cursor = collection.find({"domain_id": domain_id})
    data = await cursor.to_list(length=1000)

    result = []
    for item in data:
        item["id"] = str(item["_id"])
        item["admin_email"] = admin_email

        
        if "dept_email" not in item or not item["dept_email"]:
            if "email" in item and item["email"]:
                item["dept_email"] = item["email"]
            else:
                
                item["dept_email"] = f"dept_{item['code'].lower()}@domain.com"

        result.append(item)

    return result



@router.get("/{domain_id}/{admin_email}/{dept_id}", response_model=DepartmentResponse)
async def get_department_by_id(
    domain_id: str = Path(...),
    admin_email: str = Path(...),
    dept_id: str = Path(...)
):
    collection = get_department_collection()
    obj_id = ObjectId(dept_id)

    dept = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id
    })

    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")

    dept["id"] = str(dept["_id"])
    dept["admin_email"] = admin_email
    if "dept_email" not in dept and "email" in dept:
        dept["dept_email"] = dept["email"]

    return dept
@router.post("/import-departments", summary="Bulk import departments")
async def import_departments_file(
    file: UploadFile = File(...),
    domain_id: str = Query(...),
    admin_email: str = Query(...),
):
    """
    Import departments from CSV or JSON file.
    Required fields: name, head, code
    Optional fields: parent, is_active
    """
    try:
        collection = get_department_collection()
        content = await file.read()

        try:
            data = json.loads(content.decode("utf-8"))
            if not isinstance(data, list):
                raise ValueError("JSON data must be an array")
            df = pd.DataFrame(data)
        except Exception:
            file.file.seek(0)
            df = pd.read_csv(io.BytesIO(content))

        df.columns = df.columns.str.strip().str.replace('"', '').str.replace("'", "")

        column_mapping = {
            "name": ["name", "department", "dept_name"],
            "head": ["head", "hod", "manager", "lead"],
            "code": ["code", "dept_code", "shortcode"],
            "parent": ["parent", "parent_dept"],
            "is_active": ["is_active", "active", "status"]
        }

        actual_columns = {}
        for std_field, possible_names in column_mapping.items():
            for name in possible_names:
                if name in df.columns:
                    actual_columns[std_field] = name
                    break

        required_fields = ["name", "head", "code"]
        missing_fields = [f for f in required_fields if f not in actual_columns]
        if missing_fields:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required fields: {missing_fields}. Found columns: {list(df.columns)}"
            )

        now = datetime.utcnow()
        imported_count = 0
        updated_count = 0
        errors = []

        for index, row in df.iterrows():
            try:
                name = str(row[actual_columns["name"]]).strip()
                head = str(row[actual_columns["head"]]).strip()
                code = str(row[actual_columns["code"]]).strip().upper()
                parent = str(row[actual_columns["parent"]]).strip() if "parent" in actual_columns else None

                if not name or not head or not code:
                    errors.append(f"Row {index+1}: Missing required fields")
                    continue

                is_active = True
                if "is_active" in actual_columns:
                    val = row[actual_columns["is_active"]]
                    if isinstance(val, bool):
                        is_active = val
                    elif isinstance(val, str):
                        is_active = val.lower() in ["true", "yes", "1", "active"]
                    elif isinstance(val, (int, float)):
                        is_active = bool(val)

                dept_data = {
                    "name": name,
                    "head": head,
                    "code": code,
                    "parent": parent,
                    "is_active": is_active,
                    "domain_id": domain_id,
                    "admin_email": admin_email,
                    "updated_at": now,
                    "created_at": now,
                }

                existing = await collection.find_one({
                    "domain_id": domain_id,
                    "name": name
                })

                if existing:
                    await collection.update_one({"_id": existing["_id"]}, {"$set": dept_data})
                    updated_count += 1
                else:
                    await collection.insert_one(dept_data)
                    imported_count += 1

            except Exception as e:
                errors.append(f"Row {index+1}: {str(e)}")
                continue

        return {
            "message": "Import completed successfully",
            "summary": {
                "imported": imported_count,
                "updated": updated_count,
                "total_processed": imported_count + updated_count,
                "errors": len(errors),
            },
            "errors": errors[:10],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")