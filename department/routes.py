# router.py
from fastapi import APIRouter, File, HTTPException, Form, Path, Query, UploadFile
from datetime import datetime
import json
import logging
from bson import ObjectId
import pandas as pd
import io

from .models import DepartmentBase, DepartmentResponse
from .utils import get_department_collection

router = APIRouter( )
logger = logging.getLogger(__name__)

@router.get("/", response_model=list[DepartmentResponse])
async def get_all_departments(
    domain_id: str = Query(..., min_length=1),
    admin_email: str = Query(..., min_length=1)
):
    logger.info(f"Fetching departments for domain_id: {domain_id}, admin_email: {admin_email}")
    collection = get_department_collection()
    cursor = collection.find({"domain_id": domain_id})
    data = await cursor.to_list(length=1000)

    if not data:
        logger.info(f"No departments found for domain_id: {domain_id}")
        return []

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

    logger.info(f"Found {len(result)} departments for domain_id: {domain_id}")
    return result

@router.get("/{domain_id}/{admin_email}/{dept_id}", response_model=DepartmentResponse)
async def get_department_by_id(
    domain_id: str = Path(..., min_length=1),
    admin_email: str = Path(..., min_length=1),
    dept_id: str = Path(..., min_length=1)
):
    logger.info(f"Fetching department {dept_id} for domain_id: {domain_id}, admin_email: {admin_email}")
    collection = get_department_collection()
    try:
        obj_id = ObjectId(dept_id)
    except Exception:
        logger.error(f"Invalid dept_id: {dept_id}")
        raise HTTPException(status_code=400, detail="Invalid department ID")

    dept = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id
    })

    if not dept:
        logger.error(f"Department {dept_id} not found for domain_id: {domain_id}")
        raise HTTPException(status_code=404, detail="Department not found")

    dept["id"] = str(dept["_id"])
    dept["admin_email"] = admin_email
    if "dept_email" not in dept and "email" in dept:
        dept["dept_email"] = dept["email"]

    logger.info(f"Found department {dept_id} for domain_id: {domain_id}")
    return dept

@router.post("/save", response_model=DepartmentResponse)
async def save_department(
    domain_id: str = Form(..., min_length=1),
    admin_email: str = Form(..., min_length=1),
    department_data: str = Form(...)
):
    logger.info(f"Saving department for domain_id: {domain_id}, admin_email: {admin_email}")
    if not department_data.strip():
        logger.error("department_data is empty")
        raise HTTPException(status_code=400, detail="department_data is required")

    try:
        data = json.loads(department_data)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    collection = get_department_collection()
    now = datetime.utcnow()

    dept_email = data.get("deptEmail") or data.get("email") or data.get("dept_email")
    if not dept_email:
        logger.error("Department email is missing")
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
        logger.error("Name is missing")
        raise HTTPException(status_code=400, detail="Name is required")
    if not payload["head"]:
        logger.error("Head is missing")
        raise HTTPException(status_code=400, detail="Head is required")
    if len(payload["code"]) < 2:
        logger.error("Code is too short")
        raise HTTPException(status_code=400, detail="Code must be at least 2 characters")

    existing = await collection.find_one({
        "domain_id": domain_id,
        "name": payload["name"]
    })

    if existing:
        logger.info(f"Updating existing department: {payload['name']}")
        await collection.update_one({"_id": existing["_id"]}, {"$set": payload})
        payload["id"] = str(existing["_id"])
        payload["created_at"] = existing.get("created_at", now)
    else:
        logger.info(f"Creating new department: {payload['name']}")
        payload["created_at"] = now
        result = await collection.insert_one(payload)
        payload["id"] = str(result.inserted_id)

    logger.info(f"Saved department {payload['id']} for domain_id: {domain_id}")
    return payload

@router.patch("/{domain_id}/{admin_email}/{dept_id}", response_model=DepartmentResponse)
async def patch_department(
    domain_id: str = Path(..., min_length=1),
    admin_email: str = Path(..., min_length=1),
    dept_id: str = Path(..., min_length=1),
    payload: DepartmentBase = ...
):
    logger.info(f"Patching department {dept_id} for domain_id: {domain_id}, admin_email: {admin_email}")
    collection = get_department_collection()
    try:
        obj_id = ObjectId(dept_id)
    except Exception:
        logger.error(f"Invalid dept_id: {dept_id}")
        raise HTTPException(status_code=400, detail="Invalid department ID")

    existing = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id
    })

    if not existing:
        logger.error(f"Department {dept_id} not found for domain_id: {domain_id}")
        raise HTTPException(status_code=404, detail="Department not found")

    update_data = payload.dict(exclude_unset=True)
    if not update_data:
        logger.warning("No updates provided")
        raise HTTPException(status_code=400, detail="No updates provided")

    update_data["updated_at"] = datetime.utcnow()

    if "is_active" in update_data:
        state = "activated" if update_data["is_active"] else "deactivated"
        logger.info(f"Department {dept_id} has been {state}.")

    await collection.update_one({"_id": obj_id}, {"$set": update_data})

    updated = await collection.find_one({"_id": obj_id})
    updated["id"] = str(updated["_id"])
    updated["admin_email"] = admin_email

    logger.info(f"Patched department {dept_id} for domain_id: {domain_id}")
    return updated

@router.post("/import-departments", summary="Bulk import departments")
async def import_departments_file(
    file: UploadFile = File(...),
    domain_id: str = Query(..., min_length=1),
    admin_email: str = Query(..., min_length=1),
):
    logger.info(f"Importing departments for domain_id: {domain_id}, admin_email: {admin_email}")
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
            "is_active": ["is_active", "active", "status"],
            "dept_email": ["dept_email", "email", "department_email"],  # Added dept_email mapping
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
            logger.error(f"Missing required fields: {missing_fields}")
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

                # Extract dept_email from CSV if available
                dept_email = None
                if "dept_email" in actual_columns:
                    dept_email = str(row[actual_columns["dept_email"]]).strip()
                    if not dept_email or dept_email.lower() == "nan":
                        dept_email = None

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

                # Include dept_email in dept_data if provided
                if dept_email:
                    dept_data["dept_email"] = dept_email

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

        logger.info(f"Import completed: {imported_count} imported, {updated_count} updated, {len(errors)} errors")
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