# utils.py
"""
Utility functions and shared configurations for the HRMS/Location API module.
"""
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from bson import ObjectId
import aiofiles
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from fastapi import Depends, HTTPException, Request, UploadFile, BackgroundTasks
import gridfs
from envconfig.settings import get_settings
from globalmodels import APIResponse


settings = get_settings()
# ────────────────────────────────────────────────
#          MongoDB Connection & Collections
# ────────────────────────────────────────────────

MONGO_URI = settings.MONGO_URI

DB_NAME = "hrms_test"
LOCATIONS_COLLECTION_NAME = "locations"
EMPLOYEES_COLLECTION_NAME = "employees"
DOCUMENTS_COLLECTION_NAME = "documents"
EDUCATION_COLLECTION_NAME = "education"
EXPERIENCE_COLLECTION_NAME = "experience"
FAMILY_COLLECTION_NAME = "family"

# Singleton MongoDB client
_mongo_client: Optional[AsyncIOMotorClient] = None
_fs = None  # GridFS for file storage

def serialize_mongo(data):
    if isinstance(data, list):
        return [serialize_mongo(item) for item in data]

    if isinstance(data, dict):
        new_data = {}
        for key, value in data.items():
            if key == "_id":
                new_data["id"] = str(value)
            else:
                new_data[key] = serialize_mongo(value)
        return new_data
        
    if isinstance(data, ObjectId):
        return str(data)

    if isinstance(data, datetime):
        return data.isoformat()

    return data


def get_mongo_client() -> AsyncIOMotorClient:
    """Lazy initialization of MongoDB client"""
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = AsyncIOMotorClient(MONGO_URI)
    return _mongo_client


def get_db():
    """Get database instance"""
    return get_mongo_client()[DB_NAME]


def get_gridfs():
    """Get GridFS instance for file storage"""
    global _fs
    if _fs is None:
        _fs = gridfs.GridFS(get_db())
    return _fs


def get_locations_collection():
    """Returns the 'locations' collection"""
    return get_db()[LOCATIONS_COLLECTION_NAME]


def get_employees_collection():
    """Returns the 'employees' collection"""
    return get_db()[EMPLOYEES_COLLECTION_NAME]


def get_documents_collection():
    """Returns the 'documents' collection"""
    return get_db()[DOCUMENTS_COLLECTION_NAME]


def get_education_collection():
    """Returns the 'education' collection"""
    return get_db()[EDUCATION_COLLECTION_NAME]


def get_experience_collection():
    """Returns the 'experience' collection"""
    return get_db()[EXPERIENCE_COLLECTION_NAME]


def get_family_collection():
    """Returns the 'family' collection"""
    return get_db()[FAMILY_COLLECTION_NAME]


# ────────────────────────────────────────────────
#               Helper Functions
# ────────────────────────────────────────────────

def is_valid_objectid(id_str: str) -> bool:
    """Simple ObjectId validation"""
    try:
        ObjectId(id_str)
        return True
    except:
        return False


async def get_document_or_404(
    collection,
    query: dict,
    error_message: str = "Document not found"
):
    """
    Helper to get document or raise 404
    """
    doc = await collection.find_one(query)
    if not doc:
        raise HTTPException(status_code=404, detail=error_message)
    if "_id" in doc:
        doc["id"] = str(doc["_id"])
    return doc

def serialize_doc(data):
    if isinstance(data, list):
        return [serialize_doc(item) for item in data]

    if isinstance(data, dict):
        new_data = {}

        for key, value in data.items():
            # Convert _id → id
            if key == "_id":
                new_data["id"] = str(value)
            else:
                new_data[key] = serialize_doc(value)

        return new_data

    # Convert ObjectId
    if isinstance(data, ObjectId):
        return str(data)

    # Convert datetime
    if isinstance(data, datetime):
        return data.isoformat()

    return data


def prepare_response(doc: dict) -> dict:
    if not doc:
        return {}

    return serialize_doc(doc)


async def get_employee_profile(current_user: dict) -> dict:
    """
    Get complete employee profile with all related data
    """
    employees_collection = get_employees_collection()
    
    # Get employee by user ID or email
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Get reporting manager details if exists
    if employee.get("reporting_manager_id"):
        manager = await employees_collection.find_one(
            {"_id": ObjectId(employee["reporting_manager_id"])},
            {"first_name": 1, "last_name": 1, "email": 1, "designation": 1, "avatar_url": 1}
        )
        if manager:
            employee["reporting_manager"] = {
                "id": str(manager["_id"]),
                "name": f"{manager.get('first_name', '')} {manager.get('last_name', '')}".strip(),
                "email": manager.get("email", ""),
                "designation": manager.get("designation", {}).get("title", "") if manager.get("designation") else "",
                "avatar_url": manager.get("avatar_url")
            }
    
    # Get location details if exists
    if employee.get("location_id"):
        locations_collection = get_locations_collection()
        location = await locations_collection.find_one({"_id": ObjectId(employee["location_id"])})
        if location:
            employee["location"] = {
                "id": str(location["_id"]),
                "name": location.get("name", ""),
                "address": location.get("address", ""),
                "city": location.get("city", ""),
                "country": location.get("country", "")
            }
    
    # Format response
    return prepare_response(employee)


async def update_employee_profile(current_user: dict, payload: dict, db) -> dict:
    """
    Update employee profile information
    """
    employees_collection = db['employees']
    
    # Find employee
    employee = await employees_collection.find_one({
        "domain_id": current_user.get("domain_id"),
        "official_email": current_user.get("email")
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    update_data = {}

    incoming_contacts = payload.get("emergency_contacts")

    if incoming_contacts:
        formatted_contacts = []
        for contact in incoming_contacts:
            formatted_contacts.append({
                "_id": contact.get("_id", ObjectId()),
                "person": contact.get("person", ""),
                "relation": contact.get("relation", ""),
                "number": contact.get("number", ""),
                "isPrioritized": contact.get("isPrioritized", "")
            })
    else:
        formatted_contacts = employee.get("emergency_contacts", [])

    # Update only allowed fields
    identity_documents = {
        "pan": payload.get("pan", employee.get("pan"))  or "",
        "aadhaar": payload.get("aadhaar", employee.get("aadhaar")) or "",
        "passport": payload.get("passport", employee.get("passport")) or "",
        "uan": payload.get("uan", employee.get("uan")) or "",
        "updated_at": datetime.now(timezone.utc)
    }

    personal_info = {
        "personal_mobile": payload.get("personal_mobile", employee.get("personal_mobile")) or "",
        "personal_email": payload.get("personal_email", employee.get("personal_email")) or "",
        "emergency_contacts": formatted_contacts,
        "present_address": payload.get("present_address", employee.get("present_address")) or "",
        "permanent_address": payload.get("permanent_address", employee.get("permanent_address")) or "",
        "updated_at": datetime.now(timezone.utc)
    }

    reporting_manager = {
        "employee_id": payload.get("employee_id", employee.get("employee_id")) or "", 
        "first_name": payload.get("first_name", employee.get("first_name")) or "", 
        "last_name": payload.get("last_name", employee.get("last_name")) or "", 
        "official_email": payload.get("official_email", employee.get("official_email")) or "", 
        "role": payload.get("role", employee.get("role")) or "", 
    }
    
    update_data["personal_info"] = personal_info
    update_data["identity_documents"] = identity_documents
    update_data["reporting_manager"] = payload.get("reporting_manager")

    # Perform update
    update_res = await employees_collection.update_one(
        {"_id": employee["_id"]},
        {"$set": update_data}
    )
    print(f"Update result: {update_res.raw_result}")
    # Return updated profile
    updated = await employees_collection.find_one({"_id": employee["_id"]})
    return prepare_response(updated)


# ────────────────────────────────────────────────
#               File / Image Handling
# ────────────────────────────────────────────────

async def save_uploaded_file(
    file: UploadFile,
    employee_id: str,
    category: str,
    folder: str = "uploads"
) -> dict:
    """
    Saves uploaded file using GridFS and returns file info
    """
    if not file or not file.filename:
        return {}
    
    try:
        fs = get_gridfs()
        content = await file.read()
        
        # Generate metadata
        timestamp = datetime.utcnow()
        file_ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        
        # Store in GridFS
        file_id = fs.put(
            content,
            filename=file.filename,
            contentType=file.content_type or "application/octet-stream",
            metadata={
                "employee_id": employee_id,
                "category": category,
                "uploaded_at": timestamp,
                "size": len(content)
            }
        )
        
        return {
            "file_id": str(file_id),
            "filename": file.filename,
            "size": len(content),
            "content_type": file.content_type,
            "uploaded_at": timestamp.isoformat()
        }
        
    except Exception as e:
        print(f"Error saving file: {e}")
        return {}


async def upload_profile_avatar(current_user: dict, file: UploadFile) -> str:
    """
    Upload profile avatar for employee
    """
    employees_collection = get_employees_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Save file
    file_info = await save_uploaded_file(file, str(employee["_id"]), "avatar")
    
    if not file_info:
        raise HTTPException(status_code=500, detail="Failed to upload avatar")
    
    # Generate avatar URL
    avatar_url = f"/api/files/{file_info['file_id']}"
    
    # Update employee record
    await employees_collection.update_one(
        {"_id": employee["_id"]},
        {"$set": {"avatar_url": avatar_url, "avatar_file_id": file_info["file_id"]}}
    )
    
    return avatar_url


async def delete_profile_avatar(current_user: dict):
    """
    Delete profile avatar
    """
    employees_collection = get_employees_collection()
    fs = get_gridfs()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Delete avatar file if exists
    if employee.get("avatar_file_id"):
        try:
            fs.delete(ObjectId(employee["avatar_file_id"]))
        except:
            pass
    
    # Update employee record
    await employees_collection.update_one(
        {"_id": employee["_id"]},
        {"$unset": {"avatar_url": "", "avatar_file_id": ""}}
    )


# ────────────────────────────────────────────────
#               Document Management
# ────────────────────────────────────────────────

async def get_documents(current_user: dict) -> List[dict]:
    """
    Get all documents for current employee
    """
    employees_collection = get_employees_collection()
    documents_collection = get_documents_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        return []
    
    # Get documents
    cursor = documents_collection.find({"employee_id": str(employee["_id"])})
    documents = await cursor.to_list(length=100)
    
    return [prepare_response(doc) for doc in documents]


async def upload_document(
    current_user: dict,
    name: str,
    category: str,
    file: UploadFile,
    expiry_date: Optional[str] = None
) -> dict:
    """
    Upload a document for employee
    """
    employees_collection = get_employees_collection()
    documents_collection = get_documents_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Save file
    file_info = await save_uploaded_file(file, str(employee["_id"]), category)
    
    if not file_info:
        raise HTTPException(status_code=500, detail="Failed to upload file")
    
    # Determine document type from file extension
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    doc_type = "pdf" if ext == "pdf" else "image" if ext in ["jpg", "jpeg", "png", "gif"] else "document"
    
    # Create document record
    document = {
        "employee_id": str(employee["_id"]),
        "name": name,
        "type": doc_type,
        "category": category,
        "size": file_info["size"],
        "file_id": file_info["file_id"],
        "filename": file.filename,
        "uploaded_at": datetime.utcnow(),
        "verified_at": None,
        "verified_by": None,
        "status": "pending",
        "is_required": False,
        "expiry_date": parse_date(expiry_date) if expiry_date else None,
        "download_url": f"/api/files/{file_info['file_id']}",
        "thumbnail_url": None
    }
    
    result = await documents_collection.insert_one(document)
    document["_id"] = result.inserted_id
    
    return prepare_response(document)


async def download_document(current_user: dict, document_id: str):
    """
    Download a document file
    """
    from fastapi.responses import StreamingResponse
    import io
    
    employees_collection = get_employees_collection()
    documents_collection = get_documents_collection()
    fs = get_gridfs()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Find document
    if not is_valid_objectid(document_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    
    document = await documents_collection.find_one({
        "_id": ObjectId(document_id),
        "employee_id": str(employee["_id"])
    })
    
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Get file from GridFS
    try:
        grid_out = fs.get(ObjectId(document["file_id"]))
        content = grid_out.read()
        
        return StreamingResponse(
            io.BytesIO(content),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename={document['filename']}"}
        )
    except:
        raise HTTPException(status_code=404, detail="File not found")


# ────────────────────────────────────────────────
#               Education Management
# ────────────────────────────────────────────────

async def get_education(current_user: dict) -> List[dict]:
    """
    Get education details for current employee
    """
    employees_collection = get_employees_collection()
    education_collection = get_education_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        return []
    
    # Get education records
    cursor = education_collection.find({"employee_id": str(employee["_id"])})
    education = await cursor.to_list(length=100)
    
    return [prepare_response(edu) for edu in education]


async def add_education(current_user: dict, payload: dict, db: AsyncIOMotorDatabase) -> dict:
    """
    Add education record inside employee document
    """
    employees_collection = db['employees']
    id = current_user.get("id")
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"official_email": current_user.get("email")}
        ]
    })

    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")

    # Create education object
    education = {
        "_id": ObjectId(),  # optional but useful for updates/deletes later
        "institution_name": payload.get("institution_name"),
        "degree": payload.get("degree"),
        "specialization": payload.get("specialization", ""),
        "start_year": payload.get("start_year"),
        "end_year": payload.get("end_year", ""),
        "grade": payload.get("grade", ""),
        "is_verified": False,
        "verified_at": None,
        "documents": [],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "is_active": True
    }

    # Push into education array
    res = await employees_collection.update_one(
        {"_id": employee["_id"]},
        {
            "$push": {
                "education": education
            }
        }
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Employee not found during update")

    if res.modified_count == 0:
        raise HTTPException(status_code=500, detail="Failed to add education")

    return prepare_response(education)


async def update_education(current_user: dict, education_id: str, payload: dict, db: AsyncIOMotorDatabase) -> dict:
    employees_collection = db["employees"]

    if not is_valid_objectid(education_id):
        raise HTTPException(status_code=400, detail="Invalid education ID")

    result = await employees_collection.update_one(
        {
            "official_email": current_user.get("email"),
            "education._id": ObjectId(education_id),
        },
        {
            "$set": {
                "education.$.institution_name": payload.get("institution_name"),
                "education.$.degree": payload.get("degree"),
                "education.$.specialization": payload.get("specialization"),
                "education.$.start_year": payload.get("start_year"),
                "education.$.end_year": payload.get("end_year"),
                "education.$.grade": payload.get("grade"),
                "education.$.updated_at": datetime.utcnow()
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Education record not found")

    updated_employee = await employees_collection.find_one(
        {"official_email": current_user.get("email")}
    )
    
    return serialize_mongo(updated_employee)

async def delete_education(current_user: dict, education_id: str, db: AsyncIOMotorDatabase):
    """
    Delete education record
    """
    employees_collection = db['employees']
    education_collection = db['education']
    
    # Find employee
    employee = await employees_collection.find_one({
        "$and": [
            {"official_email": current_user.get("email")},
            {"is_active": True}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    if not is_valid_objectid(education_id):
        raise HTTPException(status_code=400, detail="Invalid education ID")
    
    result = await employees_collection.update_one(
        {
            "education": {
                "$elemMatch": {
                    "_id": ObjectId(education_id),
                    "is_active": True
                }
            }
        },
        {
            "$set": {
                "education.$.updated_at": datetime.utcnow(),
                "education.$.is_active": False
            }
        }
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Education record not found")


# ────────────────────────────────────────────────
#               Experience Management
# ────────────────────────────────────────────────

async def get_experience(current_user: dict) -> List[dict]:
    """
    Get work experience for current employee
    """
    employees_collection = get_employees_collection()
    experience_collection = get_experience_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        return []
    
    # Get experience records
    cursor = experience_collection.find({"employee_id": str(employee["_id"])})
    experience = await cursor.to_list(length=100)
    
    return [prepare_response(exp) for exp in experience]


async def add_experience(current_user: dict, payload: dict, db: AsyncIOMotorDatabase) -> dict:
    """
    Add work experience record
    """
    employees_collection = db['employees']
    experience_collection = get_experience_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Create experience record
    experience = {
        "_id": ObjectId(),
        "employee_id": str(employee["_id"]),
        "company_name": payload.get("company_name"),
        "job_title": payload.get("job_title"),
        "start_date": payload.get("start_date"),
        "end_date": payload.get("end_date"),
        "location": payload.get("location", ""),
        "is_current": payload.get("is_current", False),
        "description": payload.get("description", ""),
        "documents": [],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "is_active": True
    }

    res = await employees_collection.update_one(
        {"_id": employee["_id"]},
        {
            "$push": {
                "experience": experience
            }
        }
    )
    
    return prepare_response(experience)


async def update_experience(current_user: dict, experience_id: str, payload: dict, db: AsyncIOMotorDatabase) -> dict:
    """
    Update work experience record
    """
    employees_collection = db["employees"]
    experience_collection = get_experience_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    if not is_valid_objectid(experience_id):
        raise HTTPException(status_code=400, detail="Invalid experience ID")
    
    result = await employees_collection.update_one(
        {
            "official_email": current_user.get("email"),
            "experience._id": ObjectId(experience_id),
            "is_active": True
        },
        {
            "$set": {
                "experience.$.company_name": payload.get("company_name"),
                "experience.$.job_title": payload.get("job_title"),
                "experience.$.start_date": payload.get("start_date"),
                "experience.$.end_date": payload.get("end_date"),
                "experience.$.location": payload.get("location"),
                "experience.$.is_current": payload.get("is_current", False),
                "experience.$.description": payload.get("description"),
                "experience.$.updated_at": datetime.utcnow()
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Experience record not found")

    updated_experience = await employees_collection.find_one(
        {"official_email": current_user.get("email")}
    )
    
    return serialize_mongo(updated_experience)


async def delete_experience(current_user: dict, experience_id: str, db: AsyncIOMotorDatabase):
    """
    Delete work experience record
    """
    employees_collection = db["employees"]
    experience_collection = get_experience_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$and": [
            {"official_email": current_user.get("email")},
            {"is_active": True}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    if not is_valid_objectid(experience_id):
        raise HTTPException(status_code=400, detail="Invalid experience ID")
    
    result = await employees_collection.update_one(
        {
            "experience": {
                "$elemMatch": {
                    "_id": ObjectId(experience_id),
                    "is_active": True
                }
            }
        },
        {
            "$set": {
                "experience.$.updated_at": datetime.utcnow(),
                "experience.$.is_active": False
            }
        }
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Experience record not found")

    return result

# ────────────────────────────────────────────────
#               Family Management
# ────────────────────────────────────────────────

async def get_family_details(current_user: dict) -> dict:
    """
    Get family details for current employee
    """
    employees_collection = get_employees_collection()
    family_collection = get_family_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        return {"members": [], "total_dependents": 0, "total_nomination_percentage": 0}
    
    # Get family members
    cursor = family_collection.find({"employee_id": str(employee["_id"])})
    members = await cursor.to_list(length=100)
    
    # Calculate totals
    total_dependents = sum(1 for m in members if m.get("is_dependent", False))
    total_nomination = sum(m.get("nomination_percentage", 0) for m in members)
    
    return {
        "members": [prepare_response(m) for m in members],
        "total_dependents": total_dependents,
        "total_nomination_percentage": total_nomination
    }


async def add_family_member(current_user: dict, payload: dict, db: AsyncIOMotorClient) -> dict:
    """
    Add family member
    """
    employees_collection = db['employees']
    family_collection = db['family']
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    # Create family member record
    member = {
        "_id": ObjectId(),
        "employee_id": str(employee["_id"]),
        "name": payload.get("name"),
        "relationship": payload.get("relationship"),
        "date_of_birth": payload.get("date_of_birth"),
        "gender": payload.get("gender", ""),
        "blood_group": payload.get("blood_group", ""),
        "occupation": payload.get("occupation", ""),
        "contact_number": payload.get("contact_number", ""),
        "is_dependent": payload.get("is_dependent", False),
        "is_emergency_contact": payload.get("is_emergency_contact", False),
        "is_nomination_eligible": payload.get("is_nomination_eligible", False),
        "nomination_percentage": payload.get("nomination_percentage", 0),
        "documents": [],
        "verified_at": None,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "is_active": True
    }
    
    res = await employees_collection.update_one(
        {"_id": employee["_id"]},
        {
            "$push": {
                "family_members": member
            }
        }
    )
    
    return prepare_response(member)


async def update_family_member(current_user: dict, member_id: str, payload: dict, db: AsyncIOMotorClient) -> dict:
    """
    Update family member
    """
    employees_collection = db['employees']
    family_collection = db['family']
    
    # Find employee
    employee = await employees_collection.find_one({
        "$and": [
            {"official_email": current_user.get("email")},
            {"is_active": True}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    if not is_valid_objectid(member_id):
        raise HTTPException(status_code=400, detail="Invalid member ID")
    
    result = await employees_collection.update_one(
        {
            "official_email": current_user.get("email"),
            "family_members._id": ObjectId(member_id),
            "family_members.is_active": True
        },
        {
            "$set": {
                "family_members.$.name": payload.get("name"),
                "family_members.$.relationship": payload.get("relationship"),
                "family_members.$.date_of_birth": payload.get("date_of_birth"),
                "family_members.$.gender": payload.get("gender"),
                "family_members.$.blood_group": payload.get("blood_group"),
                "family_members.$.occupation": payload.get("occupation"),
                "family_members.$.contact_number": payload.get("contact_number"),
                "family_members.$.is_dependent": payload.get("is_dependent", False),
                "family_members.$.is_emergency_contact": payload.get("is_emergency_contact", False),
                "family_members.$.is_nomination_eligible": payload.get("is_nomination_eligible", False),
                "family_members.$.nomination_percentage": payload.get("nomination_percentage", 0),
                "family_members.$.updated_at": datetime.utcnow()
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Experience record not found")

    updated_family_member = await employees_collection.find_one(
        {"official_email": current_user.get("email")}
    )
    
    return serialize_mongo(updated_family_member)

async def delete_family_member(current_user: dict, member_id: str, db: AsyncIOMotorClient):
    """
    Delete family member
    """
    employees_collection = db['employees']
    family_collection = db['family']
    
    # Find employee
    employee = await employees_collection.find_one({
        "$and": [
            {"official_email": current_user.get("email")},
            {"is_active": True}
        ]
    })
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    
    if not is_valid_objectid(member_id):
        raise HTTPException(status_code=400, detail="Invalid member ID")
    
    result = await employees_collection.update_one(
        {
            "family_members": {
                "$elemMatch": {
                    "_id": ObjectId(member_id),
                    "is_active": True
                }
            }
        },
        {
            "$set": {
                "family_members.$.updated_at": datetime.utcnow(),
                "family_members.$.is_active": False
            }
        }
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Family member not found")


async def get_reporting_manager(current_user: dict) -> dict:
    """
    Get reporting manager details
    """
    employees_collection = get_employees_collection()
    
    # Find employee
    employee = await employees_collection.find_one({
        "$or": [
            {"user_id": current_user.get("id")},
            {"official_email": current_user.get("email")}
        ]
    })
    
    if not employee or not employee.get("reporting_manager_id"):
        return {}
    
    # Get manager
    manager = await employees_collection.find_one(
        {"_id": ObjectId(employee["reporting_manager_id"])},
        {"first_name": 1, "last_name": 1, "email": 1, "designation": 1, "avatar_url": 1}
    )
    
    if not manager:
        return {}
    
    return {
        "id": str(manager["_id"]),
        "name": f"{manager.get('first_name', '')} {manager.get('last_name', '')}".strip(),
        "email": manager.get("email", ""),
        "designation": manager.get("designation", {}).get("title", "") if manager.get("designation") else "",
        "avatar_url": manager.get("avatar_url")
    }


def parse_date(date_str: str) -> Optional[datetime]:
    """Parse date string to datetime"""
    if not date_str:
        return None
    try:
        return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
    except:
        try:
            return datetime.strptime(date_str, "%Y-%m-%d")
        except:
            return None