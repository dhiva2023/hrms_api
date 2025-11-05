import io
import json
import logging
from datetime import datetime
from bson import ObjectId
from typing import Any
import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, Path, UploadFile

from .models import DesignationBase, DesignationResponse
from .utils import get_designation_collection

router = APIRouter()
logger = logging.getLogger(__name__)

DEPARTMENT_DESIGNATION_MAP = {
    "Human Resources (HR)": [
        "HR Manager", "HR Executive", "Recruitment Specialist", "Payroll Officer", "Training & Development Coordinator"
    ],
    "Information Technology (IT)": [
        "Chief Technology Officer (CTO)", "Software Engineer", "Frontend Developer", "Backend Developer",
        "Full Stack Developer", "QA Tester", "System Administrator", "IT Support Engineer", "DevOps Engineer"
    ],
    "Finance & Accounts": [
        "Chief Financial Officer (CFO)", "Accounts Manager", "Accountant", "Payroll Executive", "Auditor", "Financial Analyst"
    ],
    "Sales & Marketing": [
        "Sales Manager", "Business Development Executive", "Marketing Manager",
        "Digital Marketing Executive", "SEO Analyst", "Sales Coordinator"
    ],
    "Operations": [
        "Operations Manager", "Process Executive", "Logistics Coordinator", "Procurement Officer", "Supply Chain Executive"
    ],
    "Administration": [
        "Admin Manager", "Office Administrator", "Receptionist", "Facilities Coordinator"
    ],
    "Research & Development (R&D)": [
        "R&D Manager", "Product Developer", "Research Analyst", "Innovation Engineer"
    ],
    "Safety & Compliance": [
        "Compliance Officer", "Safety Manager", "Quality Assurance Engineer", "Health & Safety Coordinator"
    ],
    "Design / Creative": [
        "Creative Director", "Graphic Designer", "UI/UX Designer", "Product Designer", "Content Creator"
    ],
    "Training & Development": [
        "Training Manager", "Learning & Development Specialist", "Corporate Trainer", "Instructional Designer"
    ],
    "Customer Service / Support": [
        "Customer Support Executive", "Client Relationship Manager", "Helpdesk Associate", "Customer Success Manager"
    ],
    "Production / Manufacturing": [
        "Production Manager", "Machine Operator", "Quality Controller", "Maintenance Engineer", "Shift Supervisor"
    ],
    "Procurement / Purchase": [
        "Purchase Manager", "Procurement Officer", "Vendor Coordinator", "Material Planner"
    ],
    "Legal": [
        "Legal Advisor", "Compliance Manager", "Contract Specialist", "Paralegal"
    ],
    "Strategy & Planning": [
        "Strategic Manager", "Business Analyst", "Planning Coordinator"
    ],
    "Public Relations (PR)": [
        "PR Manager", "Communications Specialist", "Media Coordinator"
    ],
    "Warehouse / Inventory": [
        "Warehouse Manager", "Storekeeper", "Inventory Executive", "Dispatch Coordinator"
    ],
    "Quality Control / Assurance": [
        "QA Manager", "QC Engineer", "Quality Inspector"
    ],
    "Maintenance / Engineering": [
        "Maintenance Engineer", "Electrical Technician", "Mechanical Supervisor"
    ],
    "Corporate / Executive": [
        "CEO", "COO", "Managing Director", "Executive Assistant"
    ],
}



@router.get("/{domain_id}/{admin_email}/{dept_name}/designations")
async def get_designations_for_department(domain_id: str, admin_email: str, dept_name: str):
    """
    Fetch both static and manually added designations under a department.
    """
    collection = get_designation_collection()


    static_designations = DEPARTMENT_DESIGNATION_MAP.get(dept_name, [])

    db_designations = await collection.find({
        "domain_id": domain_id,
        "reports_to": dept_name
    }).to_list(length=200)

    manual_designations = [d.get("name") for d in db_designations if d.get("name")]

    all_designations = sorted(set(static_designations + manual_designations))
    return {"department_name": dept_name, "designations": all_designations}



@router.post("/save", response_model=DesignationResponse)
async def save_designation(
    domain_id: str = Form(...),
    email: str = Form(...),
    designation_data: str = Form(...),
):
    if not designation_data.strip():
        raise HTTPException(status_code=400, detail="designation_data is required")

    try:
        data: dict[str, Any] = json.loads(designation_data)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")

    collection = get_designation_collection()
    now = datetime.utcnow()

    payload = {
        "name": (data.get("name") or "").strip(),
        "grade": (data.get("grade") or "").strip(),
        "reports_to": data.get("reportsTo") or data.get("reports_to") or "",
        "is_active": data.get("isActive", data.get("is_active", True)),
        "domain_id": domain_id,
        "email": email,
        "tenant": domain_id,
        "updated_at": now,
    }


    if not payload["name"]:
        raise HTTPException(status_code=400, detail="Name is required")
    if not payload["grade"]:
        raise HTTPException(status_code=400, detail="Grade is required")
    if not payload["reports_to"]:
        raise HTTPException(status_code=400, detail="Reports To is required")

    existing = await collection.find_one({"domain_id": domain_id, "name": payload["name"]})

    if existing:
        await collection.update_one({"_id": existing["_id"]}, {"$set": payload})
        payload["id"] = str(existing["_id"])
        payload["created_at"] = existing.get("created_at", now)
    else:
        payload["created_at"] = now
        result = await collection.insert_one(payload)
        payload["id"] = str(result.inserted_id)

    return payload


@router.patch("/{domain_id}/{admin_email}/{desig_id}", response_model=DesignationResponse)
async def patch_designation(
    domain_id: str = Path(...),
    admin_email: str = Path(...),
    desig_id: str = Path(...),
    payload: DesignationBase = ...,
):
    collection = get_designation_collection()

    if not desig_id or desig_id == "undefined":
        raise HTTPException(status_code=400, detail="Invalid designation ID")

    try:
        obj_id = ObjectId(desig_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid designation ID")

    existing = await collection.find_one({
        "_id": obj_id,
        "domain_id": domain_id,
        "email": admin_email,
    })

    if not existing:
        raise HTTPException(status_code=404, detail="Designation not found")

    updates = payload.dict(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No updates provided")

    updates["updated_at"] = datetime.utcnow()
    await collection.update_one({"_id": obj_id}, {"$set": updates})

    updated = await collection.find_one({"_id": obj_id})
    updated["id"] = str(updated["_id"])
    return updated


@router.get("/", response_model=list[DesignationResponse])
async def get_all_designations(domain_id: str, admin_email: str, include_inactive: bool = False):
    collection = get_designation_collection()
    query = {"domain_id": domain_id, "email": admin_email}

    if not include_inactive:
        query["is_active"] = True

    data = await collection.find(query).to_list(length=1000)
    result = []
    for item in data:
        item["id"] = str(item["_id"])
        logger.debug(f"Designation: {item.get('name')} | Active: {item.get('is_active')}")
        result.append(item)
    return result


@router.get("/{domain_id}/{admin_email}/{desig_id}", response_model=DesignationResponse)
async def get_designation_by_id(domain_id: str, admin_email: str, desig_id: str):
    collection = get_designation_collection()

    try:
        obj_id = ObjectId(desig_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid designation ID")

    desig = await collection.find_one({"_id": obj_id, "domain_id": domain_id, "email": admin_email})
    if not desig:
        raise HTTPException(status_code=404, detail="Designation not found")

    desig["id"] = str(desig["_id"])
    return desig


@router.post("/import-designations", summary="Bulk import designations")
async def import_designations_file(
    file: UploadFile = File(...),
    domain_id: str = Form(...),
    email: str = Form(...),
):
    """
    Import designations from CSV or JSON.
    Required: name, grade, reports_to
    Optional: is_active
    """
    try:
        collection = get_designation_collection()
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
            "name": ["name", "designation", "designation_name", "title"],
            "grade": ["grade", "level", "designation_grade"],
            "reports_to": ["reports_to", "reportsto", "reports to", "manager", "supervisor"],
            "is_active": ["is_active", "isactive", "active", "status"],
        }

        actual_columns = {}
        for std_field, possible_names in column_mapping.items():
            for name in possible_names:
                if name in df.columns:
                    actual_columns[std_field] = name
                    break

        missing_fields = [f for f in ["name", "grade", "reports_to"] if f not in actual_columns]
        if missing_fields:
            raise HTTPException(
                status_code=400,
                detail=f"Missing fields: {missing_fields}. Found: {list(df.columns)}",
            )

        now = datetime.utcnow()
        imported_count, updated_count = 0, 0
        errors = []

        for index, row in df.iterrows():
            try:
                name = str(row[actual_columns["name"]]).strip()
                grade = str(row[actual_columns["grade"]]).strip()
                reports_to = str(row[actual_columns["reports_to"]]).strip()

                if not name or not grade or not reports_to:
                    errors.append(f"Row {index + 1}: Missing required fields")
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

                doc = {
                    "name": name,
                    "grade": grade,
                    "reports_to": reports_to,
                    "is_active": is_active,
                    "domain_id": domain_id,
                    "email": email,
                    "tenant": domain_id,
                    "created_at": now,
                    "updated_at": now,
                }

                existing = await collection.find_one({"domain_id": domain_id, "name": name})
                if existing:
                    await collection.update_one({"_id": existing["_id"]}, {"$set": doc})
                    updated_count += 1
                else:
                    await collection.insert_one(doc)
                    imported_count += 1

            except Exception as e:
                errors.append(f"Row {index + 1}: {str(e)}")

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

    except Exception as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")
@router.get("/all-defaults", response_model=dict)
async def get_default_designations():
    defaults = [
        # 🌟 Top Management
        "Chief Executive Officer (CEO)",
        "Chief Operating Officer (COO)",
        "Chief Financial Officer (CFO)",
        "Chief Technology Officer (CTO)",
        "Managing Director",
        "General Manager",
        "Assistant General Manager",

        # 🧭 Department Heads
        "Head of Human Resources",
        "Head of Operations",
        "Head of Finance",
        "Head of Sales",
        "Head of Marketing",
        "Head of IT",
        "Head of Procurement",

        # 👔 Managerial Roles
        "Senior Manager",
        "Manager",
        "Assistant Manager",
        "Deputy Manager",
        "Branch Manager",
        "Project Manager",
        "Product Manager",
        "Operations Manager",
        "HR Manager",
        "Finance Manager",
        "Sales Manager",
        "Marketing Manager",
        "Training Manager",
        "Procurement Manager",
        "Customer Success Manager",
        "Admin Manager",
        "Quality Assurance Manager",

        # 💼 Executive / Officer Roles
        "Senior Executive",
        "Executive",
        "Junior Executive",
        "Senior Officer",
        "Officer",
        "Assistant Officer",
        "Account Officer",
        "HR Executive",
        "Sales Executive",
        "Marketing Executive",
        "Procurement Executive",
        "Operations Executive",
        "Technical Executive",
        "Support Executive",

        # 🧑‍💻 Technical / IT Roles
        "Software Engineer",
        "Senior Software Engineer",
        "Lead Engineer",
        "System Analyst",
        "IT Administrator",
        "Network Engineer",
        "Database Administrator",
        "Frontend Developer",
        "Backend Developer",
        "Full Stack Developer",
        "QA Engineer",
        "DevOps Engineer",
        "UI/UX Designer",
        "Technical Lead",
        "IT Support Technician",

        # 🧾 Finance / Accounts
        "Accountant",
        "Senior Accountant",
        "Accounts Executive",
        "Accounts Assistant",
        "Finance Analyst",
        "Cashier",
        "Auditor",

        # 🧠 Human Resources
        "HR Executive",
        "HR Assistant",
        "Recruiter",
        "Talent Acquisition Specialist",
        "HR Coordinator",
        "Payroll Executive",
        "HR Generalist",
        "Employee Relations Officer",

        # 🏢 Administration
        "Admin Executive",
        "Admin Assistant",
        "Receptionist",
        "Front Office Executive",
        "Office Assistant",
        "Facilities Coordinator",

        # 🛠️ Operations / Production
        "Operations Executive",
        "Operations Supervisor",
        "Production Engineer",
        "Production Supervisor",
        "Quality Inspector",
        "Machine Operator",
        "Maintenance Technician",
        "Warehouse Supervisor",
        "Inventory Controller",
        "Store Keeper",
        "Logistics Executive",
        "Fleet Manager",

        # 💬 Sales & Marketing
        "Sales Executive",
        "Sales Coordinator",
        "Sales Officer",
        "Area Sales Manager",
        "Business Development Executive",
        "Marketing Executive",
        "Digital Marketing Specialist",
        "Content Writer",
        "Graphic Designer",
        "Brand Manager",
        "Market Research Analyst",

        # 👩‍🏫 Training / Development
        "Trainer",
        "Learning & Development Officer",
        "Instructional Designer",
        "Corporate Trainer",

        # 💡 Research & Design
        "Research Analyst",
        "Product Designer",
        "Research Associate",
        "R&D Engineer",

        # 🧰 Support / Service
        "Customer Support Executive",
        "Service Engineer",
        "Helpdesk Executive",
        "Call Center Agent",

        # 🧑‍🎓 Entry-Level
        "Trainee",
        "Intern",
        "Graduate Engineer Trainee",
        "Management Trainee",

        # 🧍 Miscellaneous / Others
        "Security Officer",
        "Driver",
        "Housekeeping Staff",
        "Office Boy",
        "Peon"
    ]

    return {"designations": sorted(defaults)}
