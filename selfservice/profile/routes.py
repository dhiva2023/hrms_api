# selfservice.py
"""
Self-Service API Routes for HRMS
"""

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Query
from typing import Optional, List
from datetime import datetime
from . import utils
from auth import get_current_user  # Adjust import path as needed
from pydantic import BaseModel, Field

router = APIRouter(prefix="/hrmsapi/selfservice", tags=["Self Service"])

# ─────────────────────────────────────────
# Pydantic Models
# ─────────────────────────────────────────

class ProfileUpdateRequest(BaseModel):
    personal_mobile: Optional[str] = None
    personal_email: Optional[str] = None
    emergency_contact: Optional[str] = None
    personal_info: Optional[dict] = None

class EducationCreateRequest(BaseModel):
    institution_name: str
    degree: str
    specialization: Optional[str] = ""
    start_year: str
    end_year: Optional[str] = ""
    grade: Optional[str] = ""

class EducationUpdateRequest(BaseModel):
    institution_name: Optional[str] = None
    degree: Optional[str] = None
    specialization: Optional[str] = None
    start_year: Optional[str] = None
    end_year: Optional[str] = None
    grade: Optional[str] = None

class ExperienceCreateRequest(BaseModel):
    company_name: str
    job_title: str
    start_date: str
    end_date: Optional[str] = None
    location: Optional[str] = ""
    is_current: bool = False
    description: Optional[str] = ""

class ExperienceUpdateRequest(BaseModel):
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    location: Optional[str] = None
    is_current: Optional[bool] = None
    description: Optional[str] = None

class FamilyCreateRequest(BaseModel):
    name: str
    relationship: str
    date_of_birth: Optional[str] = None
    gender: Optional[str] = ""
    blood_group: Optional[str] = ""
    occupation: Optional[str] = ""
    contact_number: Optional[str] = ""
    is_dependent: bool = False
    is_emergency_contact: bool = False
    is_nomination_eligible: bool = False
    nomination_percentage: int = 0

class FamilyUpdateRequest(BaseModel):
    name: Optional[str] = None
    relationship: Optional[str] = None
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    occupation: Optional[str] = None
    contact_number: Optional[str] = None
    is_dependent: Optional[bool] = None
    is_emergency_contact: Optional[bool] = None
    is_nomination_eligible: Optional[bool] = None
    nomination_percentage: Optional[int] = None

# ─────────────────────────────────────────
# PROFILE
# ─────────────────────────────────────────

@router.get("/profile")
async def get_profile(current_user=Depends(get_current_user)):
    """Get complete employee profile"""
    profile = await utils.get_employee_profile(current_user)
    return {"success": True, "data": profile}

@router.put("/profile/update")
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user=Depends(get_current_user),
):
    """Update employee profile"""
    updated = await utils.update_employee_profile(current_user, payload.dict(exclude_unset=True))
    return {"success": True, "data": updated}

# ─────────────────────────────────────────
# AVATAR
# ─────────────────────────────────────────

@router.post("/profile/avatar")
async def upload_avatar(
    avatar: UploadFile = File(...),
    current_user=Depends(get_current_user),
):
    """Upload profile avatar"""
    url = await utils.upload_profile_avatar(current_user, avatar)
    return {"success": True, "data": {"avatar_url": url}}

@router.delete("/profile/avatar")
async def delete_avatar(current_user=Depends(get_current_user)):
    """Delete profile avatar"""
    await utils.delete_profile_avatar(current_user)
    return {"success": True}

# ─────────────────────────────────────────
# DOCUMENTS
# ─────────────────────────────────────────

@router.get("/documents")
async def get_documents(current_user=Depends(get_current_user)):
    """Get all documents for current user"""
    docs = await utils.get_documents(current_user)
    return {"success": True, "data": {"documents": docs}}

@router.post("/documents/upload")
async def upload_document(
    name: str = Form(...),
    category: str = Form(...),
    file: UploadFile = File(...),
    expiry_date: Optional[str] = Form(None),
    current_user=Depends(get_current_user),
):
    """Upload a document"""
    doc = await utils.upload_document(current_user, name, category, file, expiry_date)
    return {"success": True, "data": doc}

@router.get("/documents/download/{document_id}")
async def download_document(document_id: str, current_user=Depends(get_current_user)):
    """Download a document"""
    return await utils.download_document(current_user, document_id)

# ─────────────────────────────────────────
# EDUCATION
# ─────────────────────────────────────────

@router.get("/education")
async def get_education(current_user=Depends(get_current_user)):
    """Get education details"""
    data = await utils.get_education(current_user)
    return {"success": True, "data": data}

@router.post("/education/add")
async def add_education(
    payload: EducationCreateRequest,
    current_user=Depends(get_current_user),
):
    """Add education record"""
    edu = await utils.add_education(current_user, payload.dict())
    return {"success": True, "data": edu}

@router.put("/education/{education_id}")
async def update_education(
    education_id: str,
    payload: EducationUpdateRequest,
    current_user=Depends(get_current_user),
):
    """Update education record"""
    edu = await utils.update_education(current_user, education_id, payload.dict(exclude_unset=True))
    return {"success": True, "data": edu}

@router.delete("/education/{education_id}")
async def delete_education(
    education_id: str,
    current_user=Depends(get_current_user),
):
    """Delete education record"""
    await utils.delete_education(current_user, education_id)
    return {"success": True}

# ─────────────────────────────────────────
# EXPERIENCE
# ─────────────────────────────────────────

@router.get("/experience")
async def get_experience(current_user=Depends(get_current_user)):
    """Get work experience"""
    data = await utils.get_experience(current_user)
    return {"success": True, "data": data}

@router.post("/experience/add")
async def add_experience(
    payload: ExperienceCreateRequest,
    current_user=Depends(get_current_user),
):
    """Add work experience"""
    exp = await utils.add_experience(current_user, payload.dict())
    return {"success": True, "data": exp}

@router.put("/experience/{experience_id}")
async def update_experience(
    experience_id: str,
    payload: ExperienceUpdateRequest,
    current_user=Depends(get_current_user),
):
    """Update work experience"""
    exp = await utils.update_experience(current_user, experience_id, payload.dict(exclude_unset=True))
    return {"success": True, "data": exp}

@router.delete("/experience/{experience_id}")
async def delete_experience(
    experience_id: str,
    current_user=Depends(get_current_user),
):
    """Delete work experience"""
    await utils.delete_experience(current_user, experience_id)
    return {"success": True}

# ─────────────────────────────────────────
# FAMILY
# ─────────────────────────────────────────

@router.get("/family")
async def get_family(current_user=Depends(get_current_user)):
    """Get family details"""
    data = await utils.get_family_details(current_user)
    return {"success": True, "data": data}

@router.post("/family/member")
async def add_family_member(
    payload: FamilyCreateRequest,
    current_user=Depends(get_current_user),
):
    """Add family member"""
    member = await utils.add_family_member(current_user, payload.dict())
    return {"success": True, "data": member}

@router.put("/family/member/{member_id}")
async def update_family_member(
    member_id: str,
    payload: FamilyUpdateRequest,
    current_user=Depends(get_current_user),
):
    """Update family member"""
    member = await utils.update_family_member(current_user, member_id, payload.dict(exclude_unset=True))
    return {"success": True, "data": member}

@router.delete("/family/member/{member_id}")
async def delete_family_member(
    member_id: str,
    current_user=Depends(get_current_user),
):
    """Delete family member"""
    await utils.delete_family_member(current_user, member_id)
    return {"success": True}

# ─────────────────────────────────────────
# REPORTING MANAGER
# ─────────────────────────────────────────

@router.get("/reporting-manager")
async def get_reporting_manager(current_user=Depends(get_current_user)):
    """Get reporting manager details"""
    manager = await utils.get_reporting_manager(current_user)
    return {"success": True, "data": manager}

# ─────────────────────────────────────────
# FILE ACCESS
# ─────────────────────────────────────────

@router.get("/files/{file_id}")
async def get_file(file_id: str, current_user=Depends(get_current_user)):
    """Get file by ID (for avatars and document thumbnails)"""
    from fastapi.responses import StreamingResponse
    import io
    from bson import ObjectId
    from gridfs import GridFS
    
    if not utils.is_valid_objectid(file_id):
        raise HTTPException(status_code=400, detail="Invalid file ID")
    
    fs = utils.get_gridfs()
    
    try:
        grid_out = fs.get(ObjectId(file_id))
        content = grid_out.read()
        
        # Determine content type
        content_type = grid_out.content_type or "application/octet-stream"
        
        return StreamingResponse(
            io.BytesIO(content),
            media_type=content_type,
            headers={"Cache-Control": "public, max-age=31536000"}
        )
    except:
        raise HTTPException(status_code=404, detail="File not found")