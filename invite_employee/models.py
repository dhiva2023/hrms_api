from typing import List, Optional, Literal
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field

    
class OTPResponse(BaseModel):
    message: str
    success: bool 
    access_token: Optional[str] = None

class IdentityDocuments(BaseModel):
    pan: str
    aadhaar: str
    uan: str
    passport: str

class ReportingManager(BaseModel):
    id: str
    name: str
    email: str
    designation: str
    avatar_url: Optional[str] = None

class Designation(BaseModel):
    id: str
    title: str
    level: str

class Department(BaseModel):
    id: str
    name: str
    code: str

class EmergencyContacts(BaseModel):
  person: str
  relation: str
  number: str

class Employment(BaseModel):
    type:str
    status:str
    start_date:str
    probation_end_date:str
    confirmation_date:str

class Document(BaseModel):
    id: str
    name: str
    type: Literal["pdf" , "image" , "document" , "certificate" , "other"]
    category: Literal["identity" , "education" , "employment" , "personal" , "bank" , "medical"]
    size: int
    uploaded_at: datetime
    verified_at: str
    verified_by: str
    status: Literal["verified", "pending" , "rejected", "expired"]
    is_required: bool
    expiry_date: Optional[str] = None
    download_url: str
    thumbnail_url: Optional[str] = None

class EducationDetails(BaseModel):
  id: str
  institution_name: str
  degree: str
  specialization: str
  start_year: str
  end_year: str
  grade: str
  is_verified: bool
  documents: Optional[List[Document]] = None
  is_active: bool = True

class FamilyMember(BaseModel):
    id: str
    name: str
    relationship: str
    date_of_birth: datetime
    gender: str
    blood_group: str
    occupation: str
    contact_number: str
    is_dependent: bool
    is_emergency_contact: bool
    is_nomination_eligible: bool
    nomination_percentage: int
    documents:Optional[List[Document]]
    verified_at: Optional[str] = None
    is_active: bool = True

class PersonalInfo(BaseModel):
    personal_mobile: str = ""
    personal_email: str = ""
    present_address: str = ""
    permanent_address: str = ""
    emergency_contacts: Optional[List["EmergencyContacts"]] = None

class Experience(BaseModel):
    id: str   
    employee_id: str = ""
    company_name: str = ""
    job_title: str = ""
    start_date: str = ""
    end_date: Optional[str] = ""
    location: str = ""
    is_current: bool
    description: str
    documents: Optional[List[Document]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    is_active: bool = True

class UserModel(BaseModel):
    id:Optional[str] = None
    employee_id: str = ""
    first_name: str = ""
    last_name: str = ""
    official_email: str = ""
    date_of_birth: Optional[datetime] = None
    role: str = ""
    employment_type: str = ""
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
    is_active: bool = True
    created_at: Optional[datetime] = None
    is_active: bool = True