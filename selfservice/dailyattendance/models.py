from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, date, time
from enum import Enum
from bson import ObjectId

# ============================================================================
# Enums
# ============================================================================

class AttendanceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    LATE = "late"
    HALF_DAY = "half-day"
    LEAVE = "leave"
    HOLIDAY = "holiday"
    WEEKEND = "weekend"
    WFH = "wfh"

class PunchType(str, Enum):
    IN = "in"
    OUT = "out"

class LeaveStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"

class LeaveType(str, Enum):
    CASUAL = "casual"
    SICK = "sick"
    ANNUAL = "annual"
    MATERNITY = "maternity"
    PATERNITY = "paternity"
    UNPAID = "unpaid"
    COMPENSATORY = "compensatory"
    BEREAVEMENT = "bereavement"
    MARRIAGE = "marriage"
    OTHER = "other"

class UserRole(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"
    HR = "hr"
    ACCOUNTANT = "accountant"

class NotificationType(str, Enum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    ATTENDANCE = "attendance"
    LEAVE = "leave"
    PAYROLL = "payroll"
    SYSTEM = "system"

class ShiftType(str, Enum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    NIGHT = "night"
    FLEXIBLE = "flexible"
    ROTATIONAL = "rotational"

class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"

class MaritalStatus(str, Enum):
    SINGLE = "single"
    MARRIED = "married"
    DIVORCED = "divorced"
    WIDOWED = "widowed"

class EmploymentType(str, Enum):
    PERMANENT = "permanent"
    CONTRACT = "contract"
    INTERN = "intern"
    PROBATION = "probation"
    CONSULTANT = "consultant"
    PART_TIME = "part_time"

# ============================================================================
# Helper Classes for ObjectId Handling
# ============================================================================

class PyObjectId(ObjectId):
    """Custom type for handling MongoDB ObjectId"""
    
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    
    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid objectid")
        return ObjectId(v)
    
    @classmethod
    def __modify_schema__(cls, field_schema):
        field_schema.update(type="string")

# ============================================================================
# Base Models
# ============================================================================

class BaseModelWithConfig(BaseModel):
    """Base model with common configuration"""
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_encoders={
            ObjectId: str,
            datetime: lambda dt: dt.isoformat(),
            date: lambda d: d.isoformat(),
            time: lambda t: t.strftime("%H:%M:%S")
        }
    )

# ============================================================================
# User Models
# ============================================================================

class UserBase(BaseModelWithConfig):
    """Base user model"""
    email: EmailStr = Field(..., title="Email Address")
    name: str = Field(..., title="Full Name", min_length=2, max_length=100)
    role: UserRole = Field(UserRole.EMPLOYEE, title="User Role")
    department: Optional[str] = Field(None, title="Department")
    designation: Optional[str] = Field(None, title="Job Designation")
    employee_id: Optional[str] = Field(None, title="Employee ID")
    phone: Optional[str] = Field(None, title="Phone Number", min_length=10, max_length=15)
    avatar: Optional[str] = Field(None, title="Avatar URL")
    
class UserCreate(UserBase):
    """User creation model"""
    password: str = Field(..., title="Password", min_length=8)
    confirm_password: str = Field(..., title="Confirm Password")

class UserUpdate(BaseModelWithConfig):
    """User update model"""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    department: Optional[str] = None
    designation: Optional[str] = None
    phone: Optional[str] = None
    avatar: Optional[str] = None
    is_active: Optional[bool] = None

class UserInDB(UserBase):
    """User model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    hashed_password: str
    is_active: bool = True
    is_verified: bool = False
    last_login: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    
class UserResponse(UserBase):
    """User response model"""
    id: str
    is_active: bool
    is_verified: bool
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime

class UserProfileResponse(UserBase):
    """Detailed user profile response"""
    id: str
    is_active: bool
    is_verified: bool
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    personal_info: Optional['PersonalInfoResponse'] = None
    employment_info: Optional['EmploymentInfoResponse'] = None
    bank_info: Optional['BankInfoResponse'] = None
    emergency_contacts: List['EmergencyContactResponse'] = []

# ============================================================================
# Personal Information Models
# ============================================================================

class PersonalInfoBase(BaseModelWithConfig):
    """Personal information base model"""
    user_id: str
    date_of_birth: Optional[date] = None
    gender: Optional[Gender] = None
    marital_status: Optional[MaritalStatus] = None
    blood_group: Optional[str] = None
    nationality: Optional[str] = None
    aadhar_number: Optional[str] = None
    pan_number: Optional[str] = None
    passport_number: Optional[str] = None
    passport_expiry: Optional[date] = None
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None

class PersonalInfoCreate(PersonalInfoBase):
    """Personal info creation model"""
    pass

class PersonalInfoUpdate(BaseModelWithConfig):
    """Personal info update model"""
    date_of_birth: Optional[date] = None
    gender: Optional[Gender] = None
    marital_status: Optional[MaritalStatus] = None
    blood_group: Optional[str] = None
    nationality: Optional[str] = None
    aadhar_number: Optional[str] = None
    pan_number: Optional[str] = None
    passport_number: Optional[str] = None
    passport_expiry: Optional[date] = None
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None

class PersonalInfoInDB(PersonalInfoBase):
    """Personal info model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class PersonalInfoResponse(PersonalInfoBase):
    """Personal info response model"""
    id: str
    created_at: datetime
    updated_at: datetime

# ============================================================================
# Employment Information Models
# ============================================================================

class EmploymentInfoBase(BaseModelWithConfig):
    """Employment information base model"""
    user_id: str
    employment_type: EmploymentType = EmploymentType.PERMANENT
    joining_date: date
    confirmation_date: Optional[date] = None
    probation_end_date: Optional[date] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    reporting_manager: Optional[str] = None
    work_location: Optional[str] = None
    shift_type: ShiftType = ShiftType.MORNING
    weekly_off: List[str] = ["sunday"]
    uan_number: Optional[str] = None
    esi_number: Optional[str] = None
    pf_number: Optional[str] = None

class EmploymentInfoCreate(EmploymentInfoBase):
    """Employment info creation model"""
    pass

class EmploymentInfoUpdate(BaseModelWithConfig):
    """Employment info update model"""
    employment_type: Optional[EmploymentType] = None
    joining_date: Optional[date] = None
    confirmation_date: Optional[date] = None
    probation_end_date: Optional[date] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    reporting_manager: Optional[str] = None
    work_location: Optional[str] = None
    shift_type: Optional[ShiftType] = None
    weekly_off: Optional[List[str]] = None
    uan_number: Optional[str] = None
    esi_number: Optional[str] = None
    pf_number: Optional[str] = None

class EmploymentInfoInDB(EmploymentInfoBase):
    """Employment info model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class EmploymentInfoResponse(EmploymentInfoBase):
    """Employment info response model"""
    id: str
    created_at: datetime
    updated_at: datetime

# ============================================================================
# Bank Information Models
# ============================================================================

class BankInfoBase(BaseModelWithConfig):
    """Bank information base model"""
    user_id: str
    account_holder_name: str
    bank_name: str
    account_number: str
    confirm_account_number: str
    ifsc_code: str
    branch_name: Optional[str] = None
    account_type: str = "savings"  # savings, current
    upi_id: Optional[str] = None

class BankInfoCreate(BankInfoBase):
    """Bank info creation model"""
    pass

class BankInfoUpdate(BaseModelWithConfig):
    """Bank info update model"""
    account_holder_name: Optional[str] = None
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    ifsc_code: Optional[str] = None
    branch_name: Optional[str] = None
    account_type: Optional[str] = None
    upi_id: Optional[str] = None

class BankInfoInDB(BankInfoBase):
    """Bank info model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    is_verified: bool = False
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class BankInfoResponse(BankInfoBase):
    """Bank info response model"""
    id: str
    is_verified: bool
    verified_by: Optional[str]
    verified_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

# ============================================================================
# Emergency Contact Models
# ============================================================================

class EmergencyContactBase(BaseModelWithConfig):
    """Emergency contact base model"""
    user_id: str
    name: str
    relationship: str
    phone: str
    alternate_phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    is_primary: bool = False

class EmergencyContactCreate(EmergencyContactBase):
    """Emergency contact creation model"""
    pass

class EmergencyContactUpdate(BaseModelWithConfig):
    """Emergency contact update model"""
    name: Optional[str] = None
    relationship: Optional[str] = None
    phone: Optional[str] = None
    alternate_phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    is_primary: Optional[bool] = None

class EmergencyContactInDB(EmergencyContactBase):
    """Emergency contact model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class EmergencyContactResponse(EmergencyContactBase):
    """Emergency contact response model"""
    id: str
    created_at: datetime
    updated_at: datetime

# ============================================================================
# Attendance Models
# ============================================================================

class AttendanceBase(BaseModelWithConfig):
    """Attendance base model"""
    user_id: str
    domain_id: str
    email: EmailStr
    date: date
    day: str
    check_in: Optional[datetime] = None
    check_out: Optional[datetime] = None
    total_hours: float = 0.0
    status: AttendanceStatus = AttendanceStatus.ABSENT
    shift_name: str = "Regular Shift"
    location: str = "Office"
    late_by_minutes: Optional[int] = None
    early_by_minutes: Optional[int] = None
    overtime_hours: float = 0.0
    regular_hours: float = 0.0
    break_duration: int = 0
    approved_by: Optional[str] = None
    notes: Optional[str] = None
    device_info: Optional[str] = None

class AttendanceCreate(AttendanceBase):
    """Attendance creation model"""
    pass

class AttendanceUpdate(BaseModelWithConfig):
    """Attendance update model"""
    check_out: Optional[datetime] = None
    total_hours: Optional[float] = None
    status: Optional[AttendanceStatus] = None
    location: Optional[str] = None
    overtime_hours: Optional[float] = None
    break_duration: Optional[int] = None
    approved_by: Optional[str] = None
    notes: Optional[str] = None

class AttendanceInDB(AttendanceBase):
    """Attendance model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True

class AttendanceResponse(AttendanceBase):
    """Attendance response model"""
    id: str
    created_at: datetime
    updated_at: datetime

class PunchRequest(BaseModelWithConfig):
    """Punch in/out request model"""
    type: PunchType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    location: str = "Office"
    device_info: Optional[str] = None
    shift_name: Optional[str] = None
    notes: Optional[str] = None

class PunchResponse(BaseModelWithConfig):
    """Punch response model"""
    success: bool
    message: str
    timestamp: datetime
    type: str
    record_id: str
    total_hours: Optional[float] = None
    overtime_hours: Optional[float] = None

class MissedPunchRequest(BaseModelWithConfig):
    """Missed punch request model"""
    date: str
    type: str  # check-in or check-out
    reason: str
    requested_time: datetime = Field(default_factory=datetime.utcnow)

class AttendanceStatsResponse(BaseModelWithConfig):
    """Attendance statistics response model"""
    total_working_days: int
    present_days: int
    absent_days: int
    late_days: int
    leave_days: int
    wfh_days: int
    total_hours: float
    average_hours: float
    total_overtime: float
    monthly_trend: float
    compliance_rate: float

class AttendanceSummaryResponse(BaseModelWithConfig):
    """Attendance summary response model"""
    year: int
    monthly_stats: Dict[int, Dict[str, Union[int, float]]]
    yearly_stats: Dict[str, Union[int, float]]

# ============================================================================
# Leave Models
# ============================================================================

class LeaveBase(BaseModelWithConfig):
    """Leave base model"""
    user_id: str
    domain_id: str
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str
    status: LeaveStatus = LeaveStatus.PENDING
    applied_on: datetime = Field(default_factory=datetime.utcnow)
    half_day: bool = False
    half_day_date: Optional[date] = None
    emergency_contact: Optional[str] = None
    documents: List[str] = []

class LeaveCreate(LeaveBase):
    """Leave creation model"""
    pass

class LeaveUpdate(BaseModelWithConfig):
    """Leave update model"""
    status: Optional[LeaveStatus] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    documents: Optional[List[str]] = None

class LeaveInDB(LeaveBase):
    """Leave model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class LeaveResponse(LeaveBase):
    """Leave response model"""
    id: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    rejection_reason: Optional[str]
    created_at: datetime
    updated_at: datetime

class LeaveBalanceResponse(BaseModelWithConfig):
    """Leave balance response model"""
    user_id: str
    casual_leave: Dict[str, Union[int, float]] = {
        "total": 0,
        "used": 0,
        "remaining": 0
    }
    sick_leave: Dict[str, Union[int, float]] = {
        "total": 0,
        "used": 0,
        "remaining": 0
    }
    annual_leave: Dict[str, Union[int, float]] = {
        "total": 0,
        "used": 0,
        "remaining": 0
    }
    compensatory_leave: Dict[str, Union[int, float]] = {
        "total": 0,
        "used": 0,
        "remaining": 0
    }
    unpaid_leave: Dict[str, Union[int, float]] = {
        "total": 0,
        "used": 0,
        "remaining": 0
    }

# ============================================================================
# Shift Models
# ============================================================================

class ShiftBase(BaseModelWithConfig):
    """Shift base model"""
    name: str
    shift_type: ShiftType
    start_time: time
    end_time: time
    grace_period_in: int = 15  # minutes
    grace_period_out: int = 15  # minutes
    break_duration: int = 60  # minutes
    working_hours: float
    applicable_days: List[str] = ["monday", "tuesday", "wednesday", "thursday", "friday"]
    is_active: bool = True
    description: Optional[str] = None

class ShiftCreate(ShiftBase):
    """Shift creation model"""
    domain_id: str
    created_by: str

class ShiftUpdate(BaseModelWithConfig):
    """Shift update model"""
    name: Optional[str] = None
    shift_type: Optional[ShiftType] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    grace_period_in: Optional[int] = None
    grace_period_out: Optional[int] = None
    break_duration: Optional[int] = None
    working_hours: Optional[float] = None
    applicable_days: Optional[List[str]] = None
    is_active: Optional[bool] = None
    description: Optional[str] = None

class ShiftInDB(ShiftBase):
    """Shift model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    domain_id: str
    created_by: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ShiftResponse(ShiftBase):
    """Shift response model"""
    id: str
    domain_id: str
    created_by: str
    created_at: datetime
    updated_at: datetime

# ============================================================================
# Holiday Models
# ============================================================================

class HolidayBase(BaseModelWithConfig):
    """Holiday base model"""
    name: str
    date: date
    type: str = "public"  # public, company, religious
    description: Optional[str] = None
    is_recurring: bool = False
    applicable_to: List[str] = []  # departments or all

class HolidayCreate(HolidayBase):
    """Holiday creation model"""
    domain_id: str

class HolidayUpdate(BaseModelWithConfig):
    """Holiday update model"""
    name: Optional[str] = None
    date: Optional[date] = None # type: ignore
    type: Optional[str] = None
    description: Optional[str] = None
    is_recurring: Optional[bool] = None
    applicable_to: Optional[List[str]] = None

class HolidayInDB(HolidayBase):
    """Holiday model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    domain_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class HolidayResponse(HolidayBase):
    """Holiday response model"""
    id: str
    domain_id: str
    created_at: datetime
    updated_at: datetime

# ============================================================================
# Department Models
# ============================================================================

class DepartmentBase(BaseModelWithConfig):
    """Department base model"""
    name: str
    code: str
    head_of_department: Optional[str] = None
    parent_department: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True

class DepartmentCreate(DepartmentBase):
    """Department creation model"""
    domain_id: str

class DepartmentUpdate(BaseModelWithConfig):
    """Department update model"""
    name: Optional[str] = None
    code: Optional[str] = None
    head_of_department: Optional[str] = None
    parent_department: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None

class DepartmentInDB(DepartmentBase):
    """Department model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    domain_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class DepartmentResponse(DepartmentBase):
    """Department response model"""
    id: str
    domain_id: str
    created_at: datetime
    updated_at: datetime
    employee_count: Optional[int] = 0

# ============================================================================
# Notification Models
# ============================================================================

class NotificationBase(BaseModelWithConfig):
    """Notification base model"""
    user_id: str
    title: str
    message: str
    type: NotificationType = NotificationType.INFO
    data: Dict[str, Any] = {}
    is_read: bool = False

class NotificationCreate(NotificationBase):
    """Notification creation model"""
    pass

class NotificationInDB(NotificationBase):
    """Notification model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    read_at: Optional[datetime] = None

class NotificationResponse(NotificationBase):
    """Notification response model"""
    id: str
    created_at: datetime
    read_at: Optional[datetime]

# ============================================================================
# Audit Log Models
# ============================================================================

class AuditLogBase(BaseModelWithConfig):
    """Audit log base model"""
    user_id: str
    action: str
    resource: str
    resource_id: Optional[str] = None
    details: Dict[str, Any] = {}
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

class AuditLogCreate(AuditLogBase):
    """Audit log creation model"""
    pass

class AuditLogInDB(AuditLogBase):
    """Audit log model as stored in database"""
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class AuditLogResponse(AuditLogBase):
    """Audit log response model"""
    id: str
    timestamp: datetime

# ============================================================================
# Settings Models
# ============================================================================

class CompanySettings(BaseModelWithConfig):
    """Company settings model"""
    company_name: str
    company_email: EmailStr
    company_phone: str
    company_address: str
    company_logo: Optional[str] = None
    website: Optional[str] = None
    timezone: str = "Asia/Kolkata"
    date_format: str = "DD/MM/YYYY"
    time_format: str = "12h"
    fiscal_year_start: str = "April"
    week_start: str = "Monday"

class AttendanceSettings(BaseModelWithConfig):
    """Attendance settings model"""
    auto_approve_attendance: bool = False
    grace_period: int = 15
    half_day_threshold: float = 4.0
    overtime_enabled: bool = True
    overtime_rate: float = 1.5
    weekend_overtime_rate: float = 2.0
    holiday_overtime_rate: float = 2.5
    break_duration: int = 60
    allow_remote_attendance: bool = True
    geo_fencing_enabled: bool = False
    ip_restriction_enabled: bool = False
    allowed_ips: List[str] = []

class LeaveSettings(BaseModelWithConfig):
    """Leave settings model"""
    casual_leave_per_year: int = 12
    sick_leave_per_year: int = 12
    annual_leave_per_year: int = 15
    carry_forward_limit: int = 5
    leave_approval_required: bool = True
    allow_half_day_leave: bool = True
    min_days_for_leave_request: int = 1
    max_days_for_leave_request: int = 30
    leave_application_deadline: int = 3  # days before

class SettingsResponse(BaseModelWithConfig):
    """Settings response model"""
    company: CompanySettings
    attendance: AttendanceSettings
    leave: LeaveSettings
    updated_at: datetime
    updated_by: str

# ============================================================================
# Auth Models
# ============================================================================

class Token(BaseModelWithConfig):
    """Token response model"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class TokenData(BaseModelWithConfig):
    """Token data model"""
    user_id: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None

class LoginRequest(BaseModelWithConfig):
    """Login request model"""
    email: EmailStr
    password: str
    remember_me: bool = False

class LoginResponse(BaseModelWithConfig):
    """Login response model"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse

class RefreshTokenRequest(BaseModelWithConfig):
    """Refresh token request model"""
    refresh_token: str

class ChangePasswordRequest(BaseModelWithConfig):
    """Change password request model"""
    current_password: str
    new_password: str
    confirm_password: str

class ForgotPasswordRequest(BaseModelWithConfig):
    """Forgot password request model"""
    email: EmailStr

class ResetPasswordRequest(BaseModelWithConfig):
    """Reset password request model"""
    token: str
    new_password: str
    confirm_password: str

# ============================================================================
# Location Models (from reference)
# ============================================================================

class LocationBase(BaseModelWithConfig):
    """Location base model from reference"""
    name: str = Field(..., title="Location Name", min_length=2)
    city: str = Field(..., title="City")
    country: str = Field(..., title="Country")
    contactName: str = Field(..., title="Contact Person")
    mobileNumber: str = Field(..., title="Mobile Number", min_length=5)
    postalCode: str = Field(..., title="Postal Code")
    timeZone: str = Field(..., title="Time Zone")
    address: str = Field(..., title="Full Address")
    image: Optional[str] = Field(None, title="Image URL or Base64")
    isPrimary: Optional[bool] = Field(False, title="Is Primary Location")
    syncEnabled: Optional[bool] = Field(False, title="Sync Enabled")
    locationType: Optional[str] = Field("office", title="Location Type")
    is_active: Optional[bool] = True

class Location(LocationBase):
    """Location model with domain and email"""
    domain_id: str
    email: EmailStr

class LocationResponse(LocationBase):
    """Location response model"""
    id: str
    domain_id: str
    email: EmailStr
    created_at: datetime
    updated_at: datetime

class ActivateResponse(BaseModelWithConfig):
    """Activation response model"""
    success: bool
    message: str

# ============================================================================
# Pagination Models
# ============================================================================

class PaginationParams(BaseModelWithConfig):
    """Pagination parameters"""
    page: int = Field(1, ge=1)
    limit: int = Field(10, ge=1, le=100)
    sort_by: Optional[str] = None
    sort_order: str = Field("desc", regex="^(asc|desc)$")

class PaginatedResponse(BaseModelWithConfig):
    """Paginated response model"""
    items: List[Any]
    total: int
    page: int
    limit: int
    pages: int
    has_next: bool
    has_prev: bool

# ============================================================================
# API Response Models
# ============================================================================

class APIResponse(BaseModelWithConfig):
    """Standard API response model"""
    success: bool
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None

class ErrorResponse(BaseModelWithConfig):
    """Error response model"""
    detail: str
    error_code: Optional[str] = None
    errors: Optional[Dict[str, List[str]]] = None

# ============================================================================
# Import/Export Models
# ============================================================================

class ImportResult(BaseModelWithConfig):
    """Import result model"""
    success: bool
    total_records: int
    imported: int
    failed: int
    errors: List[Dict[str, str]] = []
    warnings: List[str] = []

class ExportRequest(BaseModelWithConfig):
    """Export request model"""
    format: str = Field("csv", regex="^(csv|excel|pdf)$")
    filters: Optional[Dict[str, Any]] = None
    fields: Optional[List[str]] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None