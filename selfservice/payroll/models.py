from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Any
from datetime import datetime

# ==================== BASE MODELS ====================

class PayrollBase(BaseModel):
    """Base model for payroll/payslip data"""
    month: str
    year: int
    payslipNumber: str
    grossSalary: float
    deductions: float
    netSalary: float
    status: str  # paid, pending, processing, failed
    paymentDate: str
    currency: str = "USD"
    isOverdue: Optional[bool] = False
    daysSincePayment: Optional[int] = None
    employeeName: str
    employeeId: str
    department: str
    basicSalary: float
    allowances: float
    taxes: float
    bonuses: float
    downloadUrl: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class PayrollQueryBase(BaseModel):
    """Base model for payroll queries"""
    subject: str
    category: str  # salary-discrepancy, tax-deduction, payslip-issue, bank-details, pf-esic, leave-payout, bonus-incentive, other
    description: str
    priority: str = "medium"  # low, medium, high
    attachment: Optional[str] = None
    status: str = "open"  # open, in-progress, resolved, closed
    assigned_to: Optional[str] = None
    responses: List[Any] = []

class UserBase(BaseModel):
    """Base model for user data"""
    name: str
    email: EmailStr
    role: str
    department: str
    employeeId: str
    avatar: Optional[str] = None
    bankAccountNumber: Optional[str] = None
    panNumber: Optional[str] = None
    uanNumber: Optional[str] = None
    pfNumber: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

# ==================== RESPONSE MODELS ====================

class PayrollResponse(PayrollBase):
    """Response model for payroll data"""
    id: str
    domain_id: str
    email: str

class PayrollSummaryResponse(BaseModel):
    """Response model for payroll summary"""
    totalGross: float
    totalNet: float
    totalDeductions: float
    averageMonthlySalary: float
    ytdBonus: float
    ytdReimbursements: float
    lastUpdated: str
    taxPaid: float
    upcomingPayment: Optional[str] = None
    pendingPayslips: int

class TaxSummaryResponse(BaseModel):
    """Response model for tax summary"""
    financialYear: str
    totalTaxableIncome: float
    taxDeducted: float
    taxRefund: float
    taxLiability: float
    form16Url: Optional[str] = None
    form26ASUrl: Optional[str] = None

class PayrollListResponse(BaseModel):
    """Response model for paginated payroll list"""
    payslips: List[PayrollResponse]
    totalCount: int
    totalPages: int
    currentPage: int
    summary: Optional[PayrollSummaryResponse] = None
    taxSummary: Optional[TaxSummaryResponse] = None

class PayrollQueryResponse(PayrollQueryBase):
    """Response model for payroll queries"""
    id: str
    domain_id: str
    email: str
    created_at: datetime
    updated_at: datetime
    is_active: bool = True

class UserResponse(UserBase):
    """Response model for user data"""
    id: str
    domain_id: str

# ==================== REQUEST MODELS ====================

class PayrollQueryCreate(BaseModel):
    """Request model for creating a payroll query"""
    subject: str
    category: str
    description: str
    priority: str = "medium"

class PayrollQueryUpdate(BaseModel):
    """Request model for updating a payroll query"""
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    response: Optional[str] = None

class PayrollFilterParams(BaseModel):
    """Model for payroll filter parameters"""
    year: Optional[str] = None
    month: Optional[str] = None
    status: Optional[str] = None
    search: Optional[str] = None
    sort_by: str = "paymentDate"
    sort_order: str = "desc"
    page: int = 1
    limit: int = 10

# ==================== ACTION RESPONSE MODELS ====================

class ActivateResponse(BaseModel):
    """Response model for activate/deactivate actions"""
    success: bool
    message: str
    domain_id: Optional[str] = None
    deactivated_count: Optional[int] = None
    deactivated_ids: Optional[List[str]] = None

class DownloadResponse(BaseModel):
    """Response model for download actions"""
    success: bool
    downloadUrl: str
    payslipNumber: str

class StatusUpdateResponse(BaseModel):
    """Response model for status updates"""
    success: bool
    message: str
    new_status: Optional[str] = None

# ==================== STATS MODELS ====================

class StatsResponse(BaseModel):
    """Response model for statistics"""
    totalPayslips: int
    pending: int
    paid: int
    failed: int
    totalAmount: float
    averageSalary: float

class DashboardStatsResponse(BaseModel):
    """Response model for dashboard statistics"""
    stats: StatsResponse
    summary: Optional[PayrollSummaryResponse] = None
    recentPayslips: List[PayrollResponse] = []
    upcomingPayments: int = 0

# ==================== EXPORT MODELS ====================

class ExportResponse(BaseModel):
    """Response model for export operations"""
    success: bool
    message: str
    fileUrl: Optional[str] = None
    downloadUrl: Optional[str] = None

# ==================== ENUMS (for reference) ====================

class QueryCategory:
    """Query categories for payroll queries"""
    SALARY_DISCREPANCY = "salary-discrepancy"
    TAX_DEDUCTION = "tax-deduction"
    PAYSLIP_ISSUE = "payslip-issue"
    BANK_DETAILS = "bank-details"
    PF_ESIC = "pf-esic"
    LEAVE_PAYOUT = "leave-payout"
    BONUS_INCENTIVE = "bonus-incentive"
    OTHER = "other"

class QueryPriority:
    """Priority levels for queries"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class QueryStatus:
    """Status values for queries"""
    OPEN = "open"
    IN_PROGRESS = "in-progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

class PayslipStatus:
    """Status values for payslips"""
    PAID = "paid"
    PENDING = "pending"
    PROCESSING = "processing"
    FAILED = "failed"

# ==================== ADDITIONAL MODELS FOR COMPLETENESS ====================

class BankDetails(BaseModel):
    """Model for bank details"""
    bankName: Optional[str] = None
    accountNumber: Optional[str] = None
    accountType: Optional[str] = None  # savings, current
    ifscCode: Optional[str] = None
    branchName: Optional[str] = None
    isVerified: bool = False

class AllowanceBreakdown(BaseModel):
    """Model for allowance breakdown"""
    basic: float
    hra: float  # House Rent Allowance
    conveyance: float
    medical: float
    special: float
    other: Optional[float] = 0

class DeductionBreakdown(BaseModel):
    """Model for deduction breakdown"""
    pf: float  # Provident Fund
    esi: float  # Employee State Insurance
    professionalTax: float
    incomeTax: float
    loan: Optional[float] = 0
    other: Optional[float] = 0

class DetailedPayslipResponse(PayrollResponse):
    """Extended payslip response with detailed breakdowns"""
    allowances: AllowanceBreakdown
    deductions: DeductionBreakdown
    earnings: dict = {}
    reimbursements: dict = {}
    netPayable: float
    paymentMethod: str  # bank, cash, cheque
    chequeNumber: Optional[str] = None
    bankReference: Optional[str] = None
    notes: Optional[str] = None

class YearlySummary(BaseModel):
    """Model for yearly summary"""
    year: int
    totalEarnings: float
    totalDeductions: float
    totalNet: float
    totalTax: float
    monthlyBreakdown: List[dict] = []

class NotificationResponse(BaseModel):
    """Model for notifications"""
    id: str
    type: str  # new-payslip, payment-processed, query-response
    title: str
    message: str
    isRead: bool
    created_at: datetime
    link: Optional[str] = None

class BulkActionResponse(BaseModel):
    """Response model for bulk operations"""
    success: bool
    message: str
    processedCount: int
    failedCount: int
    failedIds: Optional[List[str]] = None
    details: Optional[dict] = None

# ==================== AUTH MODELS ====================

class TokenResponse(BaseModel):
    """Response model for authentication"""
    access_token: str
    token_type: str
    expires_in: int
    user: UserResponse

class LoginRequest(BaseModel):
    """Request model for login"""
    email: EmailStr
    password: str
    domain_id: str

class RefreshTokenRequest(BaseModel):
    """Request model for token refresh"""
    refresh_token: str