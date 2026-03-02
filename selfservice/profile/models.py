# models.py
"""
Pydantic models for HRMS Self-Service API
"""

from pydantic import BaseModel, Field, EmailStr, ConfigDict, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime, date
from bson import ObjectId
import re

# ────────────────────────────────────────────────
#              Custom Types & Helpers
# ────────────────────────────────────────────────

class PyObjectId(str):
    """Custom type for handling MongoDB ObjectId"""
    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        from pydantic_core import core_schema
        return core_schema.str_schema()

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid objectid")
        return str(v)


# ────────────────────────────────────────────────
#              Request Models (from your code)
# ────────────────────────────────────────────────

class PersonalInfoUpdate(BaseModel):
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    emergency_contact_person: Optional[str] = None
    emergency_contact_relation: Optional[str] = None
    emergency_contact_number: Optional[str] = None
    pan_number: Optional[str] = None
    aadhaar_number: Optional[str] = None
    uan_number: Optional[str] = None
    passport_number: Optional[str] = None

    @field_validator('pan_number')
    def validate_pan(cls, v):
        if v and not re.match(r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$', v):
            raise ValueError('Invalid PAN format')
        return v

    @field_validator('aadhaar_number')
    def validate_aadhaar(cls, v):
        if v and not re.match(r'^\d{12}$', v):
            raise ValueError('Aadhaar must be 12 digits')
        return v

    @field_validator('emergency_contact_number')
    def validate_emergency_contact(cls, v):
        if v and not re.match(r'^\+?[\d\s-]{10,}$', v):
            raise ValueError('Invalid phone number format')
        return v


class ProfileUpdateRequest(BaseModel):
    personal_mobile: Optional[str] = None
    personal_email: Optional[EmailStr] = None
    emergency_contact: Optional[str] = None
    personal_info: Optional[PersonalInfoUpdate] = None

    @field_validator('personal_mobile')
    def validate_mobile(cls, v):
        if v and not re.match(r'^\+?[\d\s-]{10,}$', v):
            raise ValueError('Invalid mobile number format')
        return v


class EducationCreateRequest(BaseModel):
    institution_name: str
    degree: str
    specialization: Optional[str] = None
    start_year: str
    end_year: Optional[str] = None
    grade: Optional[str] = None
    is_verified: Optional[bool] = False

    @field_validator('start_year', 'end_year')
    def validate_year(cls, v, info):
        if v and not re.match(r'^\d{4}$', v):
            raise ValueError(f'{info.field_name} must be a 4-digit year')
        if v:
            year = int(v)
            current_year = datetime.now().year
            if year < 1900 or year > current_year + 10:
                raise ValueError(f'{info.field_name} must be between 1900 and {current_year + 10}')
        return v


class EducationUpdateRequest(BaseModel):
    institution_name: Optional[str] = None
    degree: Optional[str] = None
    specialization: Optional[str] = None
    start_year: Optional[str] = None
    end_year: Optional[str] = None
    grade: Optional[str] = None
    is_verified: Optional[bool] = None

    @field_validator('start_year', 'end_year')
    def validate_year(cls, v, info):
        if v and not re.match(r'^\d{4}$', v):
            raise ValueError(f'{info.field_name} must be a 4-digit year')
        return v


class ExperienceCreateRequest(BaseModel):
    company_name: str
    job_title: str
    start_date: date
    end_date: Optional[date] = None
    location: Optional[str] = None
    is_current: Optional[bool] = False
    description: Optional[str] = None

    @field_validator('end_date')
    def validate_dates(cls, v, info):
        values = info.data
        if not values.get('is_current') and not v:
            raise ValueError('End date is required when not current')
        if v and values.get('start_date') and v < values['start_date']:
            raise ValueError('End date cannot be before start date')
        return v


class ExperienceUpdateRequest(BaseModel):
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    location: Optional[str] = None
    is_current: Optional[bool] = None
    description: Optional[str] = None


class FamilyCreateRequest(BaseModel):
    name: str
    relationship: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    occupation: Optional[str] = None
    contact_number: Optional[str] = None
    is_dependent: Optional[bool] = False
    is_emergency_contact: Optional[bool] = False
    is_nomination_eligible: Optional[bool] = False
    nomination_percentage: Optional[int] = 0

    @field_validator('nomination_percentage')
    def validate_nomination(cls, v):
        if v and (v < 0 or v > 100):
            raise ValueError('Nomination percentage must be between 0 and 100')
        return v

    @field_validator('contact_number')
    def validate_contact(cls, v):
        if v and not re.match(r'^\+?[\d\s-]{10,}$', v):
            raise ValueError('Invalid contact number format')
        return v


class FamilyUpdateRequest(BaseModel):
    name: Optional[str] = None
    relationship: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    occupation: Optional[str] = None
    contact_number: Optional[str] = None
    is_dependent: Optional[bool] = None
    is_emergency_contact: Optional[bool] = None
    is_nomination_eligible: Optional[bool] = None
    nomination_percentage: Optional[int] = None

    @field_validator('nomination_percentage')
    def validate_nomination(cls, v):
        if v is not None and (v < 0 or v > 100):
            raise ValueError('Nomination percentage must be between 0 and 100')
        return v


# ────────────────────────────────────────────────
#              Response Models
# ────────────────────────────────────────────────

class DepartmentResponse(BaseModel):
    id: str
    name: str
    code: str


class DesignationResponse(BaseModel):
    id: str
    title: str
    level: str


class LocationResponse(BaseModel):
    id: str
    name: str
    address: str
    city: str
    country: str


class EmploymentResponse(BaseModel):
    type: str
    status: str
    start_date: str
    probation_end_date: Optional[str] = None
    confirmation_date: Optional[str] = None


class PersonalInfoResponse(BaseModel):
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    marital_status: Optional[str] = None
    blood_group: Optional[str] = None
    nationality: Optional[str] = None
    pan_number: Optional[str] = None
    aadhaar_number: Optional[str] = None
    uan_number: Optional[str] = None
    passport_number: Optional[str] = None
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    emergency_contact_person: Optional[str] = None
    emergency_contact_relation: Optional[str] = None
    emergency_contact_number: Optional[str] = None


class BankDetailsResponse(BaseModel):
    account_number: Optional[str] = None
    account_holder_name: Optional[str] = None
    bank_name: Optional[str] = None
    branch_name: Optional[str] = None
    ifsc_code: Optional[str] = None
    account_type: Optional[str] = None
    is_verified: bool = False


class ReportingManagerResponse(BaseModel):
    id: str
    name: str
    email: str
    designation: str
    avatar_url: Optional[str] = None


class ProfileResponse(BaseModel):
    employee_id: str
    first_name: str
    last_name: str
    official_email: str
    personal_email: Optional[str] = None
    personal_mobile: Optional[str] = None
    emergency_contact: Optional[str] = None
    department: Optional[DepartmentResponse] = None
    designation: Optional[DesignationResponse] = None
    location: Optional[LocationResponse] = None
    employment: EmploymentResponse
    reporting_manager: Optional[ReportingManagerResponse] = None
    personal_info: PersonalInfoResponse
    bank_details: Optional[BankDetailsResponse] = None
    avatar_url: Optional[str] = None


class DocumentResponse(BaseModel):
    id: str
    name: str
    type: Literal["pdf", "image", "document", "certificate", "other"]
    category: Literal["identity", "education", "employment", "personal", "bank", "medical"]
    size: int
    uploaded_at: str
    verified_at: Optional[str] = None
    verified_by: Optional[str] = None
    status: Literal["verified", "pending", "rejected", "expired"]
    is_required: bool
    expiry_date: Optional[str] = None
    download_url: str
    thumbnail_url: Optional[str] = None


class EducationResponse(BaseModel):
    id: str
    institution_name: str
    degree: str
    specialization: Optional[str] = None
    start_year: str
    end_year: Optional[str] = None
    grade: Optional[str] = None
    is_verified: bool
    verified_at: Optional[str] = None
    documents: List[str] = []


class ExperienceResponse(BaseModel):
    id: str
    company_name: str
    job_title: str
    start_date: str
    end_date: Optional[str] = None
    location: str
    is_current: bool
    description: str
    documents: List[str] = []


class FamilyMemberResponse(BaseModel):
    id: str
    name: str
    relationship: str
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    occupation: Optional[str] = None
    contact_number: Optional[str] = None
    is_dependent: bool
    is_emergency_contact: bool
    is_nomination_eligible: bool
    nomination_percentage: int
    documents: List[str] = []
    verified_at: Optional[str] = None


class FamilyDetailsResponse(BaseModel):
    members: List[FamilyMemberResponse]
    total_dependents: int
    total_nomination_percentage: int


class DocumentsListResponse(BaseModel):
    documents: List[DocumentResponse]


# ────────────────────────────────────────────────
#              API Response Wrapper
# ────────────────────────────────────────────────

class APIResponse(BaseModel):
    success: bool
    data: Optional[Any] = None
    message: Optional[str] = None


# ────────────────────────────────────────────────
#              Database Models (for internal use)
# ────────────────────────────────────────────────

class BaseDBModel(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {
        "populate_by_name": True,
        "arbitrary_types_allowed": True,
        "json_encoders": {ObjectId: str}
    }


class EmployeeDB(BaseDBModel):
    employee_id: str
    user_id: Optional[str] = None
    first_name: str
    last_name: str
    official_email: str
    personal_email: Optional[str] = None
    personal_mobile: Optional[str] = None
    emergency_contact: Optional[str] = None
    department_id: Optional[str] = None
    designation_id: Optional[str] = None
    location_id: Optional[str] = None
    reporting_manager_id: Optional[str] = None
    employment: Dict[str, Any]
    personal_info: Dict[str, Any]
    bank_details: Optional[Dict[str, Any]] = None
    avatar_url: Optional[str] = None
    avatar_file_id: Optional[str] = None
    is_active: bool = True


class DocumentDB(BaseDBModel):
    employee_id: str
    name: str
    type: str
    category: str
    size: int
    file_id: str
    filename: str
    uploaded_at: datetime
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    status: str
    is_required: bool = False
    expiry_date: Optional[datetime] = None
    download_url: Optional[str] = None
    thumbnail_url: Optional[str] = None


class EducationDB(BaseDBModel):
    employee_id: str
    institution_name: str
    degree: str
    specialization: str = ""
    start_year: str
    end_year: str = ""
    grade: str = ""
    is_verified: bool = False
    verified_at: Optional[datetime] = None
    documents: List[str] = []


class ExperienceDB(BaseDBModel):
    employee_id: str
    company_name: str
    job_title: str
    start_date: str
    end_date: Optional[str] = None
    location: str = ""
    is_current: bool = False
    description: str = ""
    documents: List[str] = []


class FamilyDB(BaseDBModel):
    employee_id: str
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
    documents: List[str] = []
    verified_at: Optional[datetime] = None


# ────────────────────────────────────────────────
#              File Upload Models
# ────────────────────────────────────────────────

class FileInfo(BaseModel):
    file_id: str
    filename: str
    size: int
    content_type: str
    uploaded_at: str


class AvatarUploadResponse(BaseModel):
    avatar_url: str


class DocumentUploadResponse(BaseModel):
    id: str
    name: str
    category: str
    size: int
    uploaded_at: str
    status: str
    download_url: str


# ────────────────────────────────────────────────
#              Token Models
# ────────────────────────────────────────────────

class TokenData(BaseModel):
    username: Optional[str] = None
    user_id: Optional[str] = None
    email: Optional[str] = None
    roles: List[str] = []


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: int