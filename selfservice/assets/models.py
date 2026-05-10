from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum

# ============================
# Enums for type safety
# ============================

class AssetStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"
    MAINTENANCE = "Maintenance"
    ASSIGNED = "Assigned"
    AVAILABLE = "Available"
    DECOMMISSIONED = "Decommissioned"
    LOST = "Lost"
    STOLEN = "Stolen"

class AssetCondition(str, Enum):
    EXCELLENT = "Excellent"
    GOOD = "Good"
    FAIR = "Fair"
    POOR = "Poor"
    BROKEN = "Broken"
    REPAIRING = "Repairing"

class AssetPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class AssetCategory(str, Enum):
    LAPTOP = "laptop"
    MONITOR = "monitor"
    MOBILE = "mobile"
    ACCESSORIES = "accessories"
    NETWORK = "network"
    SOFTWARE = "software"
    PRINTER = "printer"
    OTHER = "other"

class RequestStatus(str, Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    CANCELLED = "Cancelled"
    FULFILLED = "Fulfilled"
    PROCESSING = "Processing"

class RequestUrgency(str, Enum):
    NORMAL = "normal"
    SOON = "soon"
    ASAP = "asap"

# ============================
# Asset Base Models
# ============================

class AssetBase(BaseModel):
    """Base model for asset data"""
    name: str = Field(..., description="Asset name", min_length=1, max_length=200)
    category: AssetCategory = Field(..., description="Asset category")
    status: AssetStatus = Field(default=AssetStatus.AVAILABLE, description="Current status")
    asset_id: Optional[str] = Field(None, description="Unique asset identifier")
    serial_number: Optional[str] = Field(None, description="Manufacturer serial number")
    description: Optional[str] = Field(None, description="Asset description", max_length=1000)
    
    # Assignment fields
    assigned_to_email: Optional[EmailStr] = Field(None, description="Email of assigned user")
    assigned_to_name: Optional[str] = Field(None, description="Name of assigned user")
    assigned_by: Optional[str] = Field(None, description="Who assigned the asset")
    assigned_at: Optional[datetime] = Field(None, description="When asset was assigned")
    
    # Location fields
    location: Optional[str] = Field(None, description="Physical location")
    department: Optional[str] = Field(None, description="Department owning/using the asset")
    
    # Asset details
    condition: AssetCondition = Field(default=AssetCondition.GOOD, description="Current condition")
    value: float = Field(default=0.0, description="Monetary value", ge=0)
    priority: AssetPriority = Field(default=AssetPriority.MEDIUM, description="Asset priority")
    
    # Dates
    purchase_date: Optional[str] = Field(None, description="Date of purchase")
    purchase_cost: Optional[float] = Field(None, description="Purchase cost", ge=0)
    warranty_expiry: Optional[str] = Field(None, description="Warranty expiration date")
    warranty_provider: Optional[str] = Field(None, description="Warranty provider")
    
    # Maintenance
    last_maintenance: Optional[str] = Field(None, description="Last maintenance date")
    next_maintenance: Optional[str] = Field(None, description="Next scheduled maintenance")
    maintenance_interval_days: Optional[int] = Field(None, description="Maintenance interval in days")
    
    # Additional fields
    supplier: Optional[str] = Field(None, description="Asset supplier/vendor")
    invoice_number: Optional[str] = Field(None, description="Purchase invoice number")
    notes: Optional[str] = Field(None, description="Additional notes", max_length=2000)
    
    # Specifications (dynamic based on category)
    specifications: Optional[Dict[str, Any]] = Field(default={}, description="Category-specific specifications")

class AssetCreate(AssetBase):
    """Model for creating a new asset"""
    email: EmailStr = Field(..., description="User email")
    domain_id: str = Field(..., description="Domain ID")
    created_by: Optional[str] = Field(None, description="Who created the asset")

class AssetUpdate(BaseModel):
    """Model for updating an existing asset"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    category: Optional[AssetCategory] = None
    status: Optional[AssetStatus] = None
    serial_number: Optional[str] = None
    description: Optional[str] = Field(None, max_length=1000)
    assigned_to_email: Optional[EmailStr] = None
    assigned_to_name: Optional[str] = None
    location: Optional[str] = None
    department: Optional[str] = None
    condition: Optional[AssetCondition] = None
    value: Optional[float] = Field(None, ge=0)
    priority: Optional[AssetPriority] = None
    purchase_date: Optional[str] = None
    purchase_cost: Optional[float] = Field(None, ge=0)
    warranty_expiry: Optional[str] = None
    warranty_provider: Optional[str] = None
    last_maintenance: Optional[str] = None
    next_maintenance: Optional[str] = None
    maintenance_interval_days: Optional[int] = None
    supplier: Optional[str] = None
    invoice_number: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=2000)
    specifications: Optional[Dict[str, Any]] = None

class AssetResponse(AssetBase):
    """Model for asset response"""
    id: str = Field(..., description="MongoDB ObjectId")
    email: EmailStr
    domain_id: str
    created_at: datetime
    updated_at: datetime
    created_by: str
    history: List[Dict[str, Any]] = Field(default=[], description="Asset history")
    image_urls: List[str] = Field(default=[], description="Asset images")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================
# Asset Request Models
# ============================

class RequestedAssetItem(BaseModel):
    """Individual asset in a request"""
    assetId: str = Field(..., description="Asset ID or ObjectId")
    quantity: int = Field(default=1, ge=1, le=100, description="Quantity requested")
    name: Optional[str] = None
    category: Optional[str] = None

class AssetRequestBase(BaseModel):
    """Base model for asset requests"""
    justification: str = Field(..., description="Reason for request", min_length=10, max_length=2000)
    priority: AssetPriority = Field(default=AssetPriority.MEDIUM)
    urgency: RequestUrgency = Field(default=RequestUrgency.NORMAL)
    notes: Optional[str] = Field(None, max_length=1000)
    
    # Department info
    department: Optional[str] = None
    cost_center: Optional[str] = None
    project: Optional[str] = None
    
    # Expected dates
    expected_by: Optional[str] = Field(None, description="Expected delivery date")
    expected_return_date: Optional[str] = Field(None, description="Expected return date (if temporary)")

class AssetRequestCreate(AssetRequestBase):
    """Model for creating an asset request"""
    email: EmailStr = Field(..., description="Requester email")
    domain_id: str = Field(..., description="Domain ID")
    requested_by: Optional[str] = Field(None, description="Requester name")
    requested_by_name: Optional[str] = Field(None, description="Requester full name")
    assets: List[RequestedAssetItem] = Field(..., min_items=1, max_items=50)

class AssetRequestUpdate(BaseModel):
    """Model for updating an asset request"""
    justification: Optional[str] = Field(None, min_length=10, max_length=2000)
    priority: Optional[AssetPriority] = None
    urgency: Optional[RequestUrgency] = None
    notes: Optional[str] = Field(None, max_length=1000)
    department: Optional[str] = None
    cost_center: Optional[str] = None
    project: Optional[str] = None
    expected_by: Optional[str] = None
    expected_return_date: Optional[str] = None

class AssetRequestResponse(AssetRequestBase):
    """Model for asset request response"""
    id: str = Field(..., description="MongoDB ObjectId")
    request_id: str = Field(..., description="Unique request identifier")
    email: EmailStr
    domain_id: str
    requested_by: str
    requested_by_name: Optional[str]
    assets: List[Dict[str, Any]]
    total_items: int
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
    history: List[Dict[str, Any]] = Field(default=[])
    
    # Approval fields
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    cancelled_by: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    cancelled_reason: Optional[str] = None
    
    # Fulfillment
    fulfilled_by: Optional[str] = None
    fulfilled_at: Optional[datetime] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================
# Maintenance Models
# ============================

class MaintenanceBase(BaseModel):
    """Base model for maintenance records"""
    asset_id: str = Field(..., description="Asset ID")
    maintenance_type: Literal["preventive", "corrective", "emergency", "scheduled"] = "scheduled"
    description: str = Field(..., min_length=5, max_length=2000)
    priority: AssetPriority = Field(default=AssetPriority.MEDIUM)
    
    # Dates
    scheduled_date: Optional[str] = None
    completed_date: Optional[str] = None
    
    # Cost
    estimated_cost: Optional[float] = Field(None, ge=0)
    actual_cost: Optional[float] = Field(None, ge=0)
    
    # Service provider
    service_provider: Optional[str] = None
    technician: Optional[str] = None
    
    # Status
    status: Literal["scheduled", "in_progress", "completed", "cancelled"] = "scheduled"
    
    # Notes
    notes: Optional[str] = Field(None, max_length=2000)
    resolution: Optional[str] = Field(None, max_length=2000)

class MaintenanceCreate(MaintenanceBase):
    """Model for creating maintenance record"""
    email: EmailStr
    domain_id: str
    created_by: str
    reported_by: Optional[str] = None

class MaintenanceResponse(MaintenanceBase):
    """Model for maintenance response"""
    id: str
    maintenance_id: str
    email: EmailStr
    domain_id: str
    created_at: datetime
    updated_at: datetime
    created_by: str
    reported_by: Optional[str]
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================
# Category Models
# ============================

class CategoryField(BaseModel):
    """Field definition for category specifications"""
    name: str
    type: Literal["string", "number", "boolean", "date", "select"]
    label: str
    required: bool = False
    options: Optional[List[str]] = None  # For select type
    placeholder: Optional[str] = None

class AssetCategoryBase(BaseModel):
    """Model for asset categories"""
    name: str = Field(..., description="Category name (e.g., 'laptop')")
    display_name: str = Field(..., description="Display name (e.g., 'Laptops')")
    icon: str = Field(default="Box", description="Icon name")
    description: Optional[str] = None
    color: str = Field(default="blue", description="Theme color")
    fields: List[CategoryField] = Field(default=[], description="Category-specific fields")
    is_active: bool = True
    parent_category: Optional[str] = None

class AssetCategoryResponse(AssetCategoryBase):
    """Model for category response"""
    id: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# ============================
# Analytics Models
# ============================

class AssetStats(BaseModel):
    """Model for asset statistics"""
    total: int
    active: int
    inactive: int
    maintenance: int
    assigned: int
    available: int
    high_priority: int
    my_assets_count: int
    my_assets: List[Dict[str, Any]]

class CategoryStats(BaseModel):
    """Model for category statistics"""
    id: str
    name: str
    count: int
    available: int
    assigned: int
    maintenance: int

class DashboardStats(BaseModel):
    """Model for dashboard statistics"""
    total_assets: int
    total_value: float
    assets_by_status: Dict[str, int]
    assets_by_category: Dict[str, int]
    recent_activities: List[Dict[str, Any]]
    upcoming_maintenance: List[Dict[str, Any]]
    pending_requests: int

class DepreciationStats(BaseModel):
    """Model for depreciation statistics"""
    total_original_value: float
    total_current_value: float
    depreciation_amount: float
    depreciation_percentage: float
    assets_by_age: Dict[str, int]
    total_assets: int

# ============================


# ============================
# Export Models
# ============================

class ExportOptions(BaseModel):
    """Model for export options"""
    format: Literal["csv", "json", "excel"] = "csv"
    include_history: bool = False
    include_specifications: bool = True
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
    categories: Optional[List[str]] = None
    statuses: Optional[List[str]] = None

# ============================
# History Models
# ============================

class HistoryEntry(BaseModel):
    """Model for history entry"""
    action: str
    timestamp: datetime
    user: str
    details: str
    changes: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

# ============================
# Filter Models
# ============================

class AssetFilter(BaseModel):
    """Model for filtering assets"""
    status: Optional[List[AssetStatus]] = None
    category: Optional[List[AssetCategory]] = None
    priority: Optional[List[AssetPriority]] = None
    assigned_to: Optional[str] = None
    department: Optional[str] = None
    location: Optional[str] = None
    condition: Optional[List[AssetCondition]] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    search: Optional[str] = None
    maintenance_due: Optional[bool] = None

class PaginatedResponse(BaseModel):
    """Model for paginated responses"""
    assets: List[AssetResponse]
    total_count: int
    page: int
    limit: int
    total_pages: int
    filters_applied: Dict[str, Any]

# ============================
# Bulk Operations Models
# ============================

class BulkAssign(BaseModel):
    """Model for bulk assignment"""
    asset_ids: List[str] = Field(..., min_items=1, max_items=50)
    assigned_to_email: EmailStr
    assigned_to_name: Optional[str] = None
    notes: Optional[str] = None

class BulkUpdate(BaseModel):
    """Model for bulk update"""
    asset_ids: List[str] = Field(..., min_items=1, max_items=50)
    update_data: Dict[str, Any]
    notes: Optional[str] = None

class BulkOperationResult(BaseModel):
    """Model for bulk operation result"""
    status: str
    message: str
    updated_count: int
    failed_count: int
    failed_assets: List[Dict[str, Any]]
    created_assets: Optional[List[AssetResponse]] = None

# ============================
# Simple Models (like your logo model)
# ============================

class AssetImage(BaseModel):
    """Model for asset image"""
    image_url: Optional[str] = None
    image_id: Optional[str] = None
    uploaded_at: Optional[datetime] = None
    uploaded_by: Optional[str] = None
    is_primary: bool = False

class AssetDocument(BaseModel):
    """Model for asset documents (invoices, manuals, etc.)"""
    document_url: Optional[str] = None
    document_name: Optional[str] = None
    document_type: Optional[str] = None
    uploaded_at: Optional[datetime] = None
    uploaded_by: Optional[str] = None

class AssetChecklist(BaseModel):
    """Model for asset checkout checklist"""
    item: str
    checked: bool = False
    checked_by: Optional[str] = None
    checked_at: Optional[datetime] = None
    notes: Optional[str] = None

# ============================
# Request/Response Wrappers
# ============================

class ApiResponse(BaseModel):
    """Standard API response wrapper"""
    status: str
    message: str
    data: Optional[Any] = None

class ErrorResponse(BaseModel):
    """Error response model"""
    detail: str
    status_code: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# ============================
# Configuration Models
# ============================

class AssetSettings(BaseModel):
    """Model for asset module settings"""
    domain_id: str
    auto_generate_asset_id: bool = True
    asset_id_prefix: str = "AST"
    require_approval_for_requests: bool = True
    maintenance_reminder_days: int = 7
    warranty_reminder_days: int = 30
    allow_employee_requests: bool = True
    max_requests_per_employee: int = 10
    default_maintenance_interval: int = 180  # days
    notification_emails: List[EmailStr] = []
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# Export all models
__all__ = [
    # Enums
    'AssetStatus',
    'AssetCondition',
    'AssetPriority',
    'AssetCategory',
    'RequestStatus',
    'RequestUrgency',
    
    # Asset models
    'AssetBase',
    'AssetCreate',
    'AssetUpdate',
    'AssetResponse',
    
    # Request models
    'RequestedAssetItem',
    'AssetRequestBase',
    'AssetRequestCreate',
    'AssetRequestUpdate',
    'AssetRequestResponse',
    
    # Maintenance models
    'MaintenanceBase',
    'MaintenanceCreate',
    'MaintenanceResponse',
    
    # Category models
    'CategoryField',
    'AssetCategoryBase',
    'AssetCategoryResponse',
    
    # Analytics models
    'AssetStats',
    'CategoryStats',
    'DashboardStats',
    'DepreciationStats',
    
    # Export models
    'ExportOptions',
    
    # History models
    'HistoryEntry',
    
    # Filter models
    'AssetFilter',
    'PaginatedResponse',
    
    # Bulk operations
    'BulkAssign',
    'BulkUpdate',
    'BulkOperationResult',
    
    # Simple models
    'AssetImage',
    'AssetDocument',
    'AssetChecklist',
    
    # Response wrappers
    'ApiResponse',
    'ErrorResponse',
    
    # Settings
    'AssetSettings'
]