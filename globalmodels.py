from typing import Optional, Any
from pydantic import BaseModel
from typing import List, Optional, Literal
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field
from datetime import datetime
from sqlalchemy import Column, DateTime, Boolean

class BaseModelMixin:
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)

class APIResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Any] = None

class OTPResponse(BaseModel):
    message: str
    success: bool 
    access_token: Optional[str] = None

class IdentityDocuments(BaseModel):
    pan: str
    aadhaar: str
    uan: str
    passport: str

class Designation(BaseModel):
    id: Optional[str] = None
    title: Optional[str] = None
    level: Optional[str] = None

class ReportingManager(BaseModel):
    employee_id: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    official_email: Optional[str] = None
    designation: Optional[Designation] = None
    role: Optional[str] = None
    avatar_url: Optional[str] = None

class Department(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    code: Optional[str] = None

class EmergencyContacts(BaseModel):
  person: Optional[str] = None
  relation: Optional[str] = None
  number: Optional[str] = None
  isPrioritized: Optional[bool] = False

class Employment(BaseModel):
    type:Optional[str] = None
    status:Optional[str] = None
    start_date:Optional[str] = None
    probation_end_date:Optional[str] = None
    confirmation_date:Optional[str] = None

class Document(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    type: Literal["pdf" , "image" , "document" , "certificate" , "other"]
    category: Literal["identity" , "education" , "employment" , "personal" , "bank" , "medical"]
    size: int
    uploaded_at: datetime
    verified_at: Optional[str] = None
    verified_by: Optional[str] = None
    status: Literal["verified", "pending" , "rejected", "expired"]
    is_required: bool
    expiry_date: Optional[str] = None
    download_url: Optional[str] = None
    thumbnail_url: Optional[str] = None

class EducationDetails(BaseModel):
  id: Optional[str] = None
  institution_name: Optional[str] = None
  degree: Optional[str] = None
  specialization: Optional[str] = None
  start_year: Optional[str] = None
  end_year: Optional[str] = None
  grade: Optional[str] = None
  is_verified: Optional[bool] = False
  documents: Optional[List[Document]] = None
  is_active: Optional[bool] = True

class FamilyMember(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    relationship: Optional[str] = None
    date_of_birth: datetime
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    occupation: Optional[str] = None
    contact_number: Optional[str] = None

    is_dependent: Optional[bool] = False
    is_emergency_contact: Optional[bool] = False
    is_nomination_eligible: Optional[bool] = False
    nomination_percentage: Optional[int] = 0
    documents:Optional[List[Document]] = None
    verified_at: Optional[str] = None
    is_active: Optional[bool] = True

class PersonalInfo(BaseModel):
    personal_mobile: Optional[str] = None
    personal_email: Optional[str] = None
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    emergency_contacts: Optional[List["EmergencyContacts"]] = None

class Experience(BaseModel):
    id: Optional[str] = None   
    employee_id: Optional[str] = None
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = ""
    location: Optional[str] = None
    is_current: Optional[bool] = False
    description: Optional[str] = None
    documents: Optional[List[Document]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    is_active: Optional[bool] = True

class UserModel(BaseModel):
    id:Optional[str] = None
    employee_id: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    official_email: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    role: Optional[str] = None
    employment_type: Optional[str] = None
    date_of_joining: Optional[datetime] = None
    email_verified: bool = False
    
    personal_info: Optional[PersonalInfo] = None
    reporting_manager: Optional[ReportingManager] = None
    education: Optional[List[EducationDetails]] = Field(default_factory=list)
    experience: Optional[List[Experience]] = Field(default_factory=list)
    identity_documents: Optional[IdentityDocuments] = None
    family_members: Optional[List[FamilyMember]] = Field(default_factory=list)
    designation: Optional[Designation] = None
    department: Optional[Department] = None
    employment: Optional[List[Employment]] = Field(default_factory=list)

    avatar_url: Optional[str] = None
    documents: Optional[List[Document]] = Field(default_factory=list)
    teams: Optional[List[str]] = Field(default_factory=list)
    domain_id: Optional[str] = None
    is_active: Optional[bool] = True
    created_at: Optional[datetime] = None