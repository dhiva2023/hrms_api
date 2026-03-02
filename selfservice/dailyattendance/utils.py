import os
import hashlib
import hmac
import jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging
from passlib.context import CryptContext
import redis.asyncio as redis # pyright: ignore[reportMissingImports]
import json

# Environment variables
MONGO_URI = os.getenv(
    "MONGO_URI", 
    "mongodb+srv://admin:3Kdp4Vb85XUqKB4w@cluster0.wlpvoho.mongodb.net/"
)
DB_NAME = os.getenv("DB_NAME", "test_db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
JWT_SECRET = os.getenv("JWT_SECRET", "your-secret-key-change-in-production")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# MongoDB Connection
client: Optional[AsyncIOMotorClient] = None
db: Optional[AsyncIOMotorDatabase] = None

# Redis Connection
redis_client: Optional[redis.Redis] = None

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security
security = HTTPBearer()

# Logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# ============================================================================
# MongoDB Connection Functions
# ============================================================================

async def connect_to_mongo():
    """Initialize MongoDB connection"""
    global client, db
    try:
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DB_NAME]
        # Verify connection
        await client.admin.command('ping')
        logger.info(f"Connected to MongoDB: {DB_NAME}")
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB: {str(e)}")
        raise

async def close_mongo_connection():
    """Close MongoDB connection"""
    global client
    if client:
        client.close()
        logger.info("MongoDB connection closed")

def get_database() -> AsyncIOMotorDatabase:
    """Get database instance"""
    if db is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection not initialized"
        )
    return db

# ============================================================================
# Collection Access Functions
# ============================================================================

def get_attendance_collection():
    """Return the attendance collection"""
    return db["attendance"]

def get_users_collection():
    """Return the users collection"""
    return db["users"]

def get_leaves_collection():
    """Return the leaves collection"""
    return db["leaves"]

def get_holidays_collection():
    """Return the holidays collection"""
    return db["holidays"]

def get_shifts_collection():
    """Return the shifts collection"""
    return db["shifts"]

def get_departments_collection():
    """Return the departments collection"""
    return db["departments"]

def get_audit_logs_collection():
    """Return the audit logs collection"""
    return db["audit_logs"]

def get_notifications_collection():
    """Return the notifications collection"""
    return db["notifications"]

def get_settings_collection():
    """Return the settings collection"""
    return db["settings"]

# ============================================================================
# Redis Connection Functions
# ============================================================================

async def connect_to_redis():
    """Initialize Redis connection"""
    global redis_client
    try:
        redis_client = redis.from_url(
            REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
        await redis_client.ping()
        logger.info("Connected to Redis")
    except Exception as e:
        logger.warning(f"Failed to connect to Redis: {str(e)}")
        redis_client = None

async def close_redis_connection():
    """Close Redis connection"""
    global redis_client
    if redis_client:
        await redis_client.close()
        logger.info("Redis connection closed")

def get_redis_client() -> Optional[redis.Redis]:
    """Get Redis client instance"""
    return redis_client

# ============================================================================
# Authentication Functions
# ============================================================================

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

def create_refresh_token(data: dict) -> str:
    """Create JWT refresh token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Get current user from JWT token"""
    token = credentials.credentials
    payload = decode_token(token)
    
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )
    
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    # Get user from database
    users_collection = get_users_collection()
    user = await users_collection.find_one({"_id": ObjectId(user_id)})
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated"
        )
    
    return UserInDB(**user)

# ============================================================================
# Attendance Helper Functions
# ============================================================================

def calculate_total_hours(check_in: datetime, check_out: datetime) -> float:
    """Calculate total hours between check-in and check-out"""
    if not check_in or not check_out:
        return 0.0
    delta = check_out - check_in
    # Subtract break time (default 1 hour for full day)
    total_seconds = delta.total_seconds()
    if total_seconds > 5 * 3600:  # More than 5 hours
        total_seconds -= 3600  # Subtract 1 hour break
    return round(total_seconds / 3600, 2)

def calculate_overtime(
    check_in: datetime,
    check_out: datetime,
    shift_start: datetime,
    shift_end: datetime
) -> float:
    """Calculate overtime hours"""
    if not check_in or not check_out:
        return 0.0
    
    scheduled_hours = (shift_end - shift_start).total_seconds() / 3600
    actual_hours = calculate_total_hours(check_in, check_out)
    
    overtime = max(0, actual_hours - scheduled_hours)
    return round(overtime, 2)

def is_late(check_in: datetime, shift_start: datetime, grace_minutes: int = 15) -> bool:
    """Check if check-in is late"""
    if not check_in:
        return False
    late_threshold = shift_start + timedelta(minutes=grace_minutes)
    return check_in > late_threshold

def calculate_late_minutes(check_in: datetime, shift_start: datetime) -> int:
    """Calculate minutes late"""
    if not check_in or check_in <= shift_start:
        return 0
    delta = check_in - shift_start
    return int(delta.total_seconds() / 60)

def is_early_departure(check_out: datetime, shift_end: datetime, grace_minutes: int = 15) -> bool:
    """Check if check-out is early"""
    if not check_out:
        return False
    early_threshold = shift_end - timedelta(minutes=grace_minutes)
    return check_out < early_threshold

def calculate_early_minutes(check_out: datetime, shift_end: datetime) -> int:
    """Calculate minutes early departure"""
    if not check_out or check_out >= shift_end:
        return 0
    delta = shift_end - check_out
    return int(delta.total_seconds() / 60)

def get_month_date_range(year: int, month: int) -> tuple[datetime, datetime]:
    """Get start and end dates for a given month"""
    start_date = datetime(year, month, 1, 0, 0, 0)
    if month == 12:
        end_date = datetime(year + 1, 1, 1, 0, 0, 0) - timedelta(seconds=1)
    else:
        end_date = datetime(year, month + 1, 1, 0, 0, 0) - timedelta(seconds=1)
    return start_date, end_date

def get_week_start_end(date: datetime) -> tuple[datetime, datetime]:
    """Get start and end of week for a given date"""
    start = date - timedelta(days=date.weekday())
    start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=6, hours=23, minutes=59, seconds=59)
    return start, end

# ============================================================================
# ObjectId Helper Functions
# ============================================================================

def validate_object_id(id_str: str, field_name: str = "ID") -> ObjectId:
    """Validate and convert string to ObjectId"""
    try:
        return ObjectId(id_str)
    except:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name} format"
        )

def convert_objectids_to_str(obj: Any) -> Any:
    """Convert ObjectId fields to strings in a dictionary or list"""
    if isinstance(obj, dict):
        return {
            key: convert_objectids_to_str(value)
            for key, value in obj.items()
        }
    elif isinstance(obj, list):
        return [convert_objectids_to_str(item) for item in obj]
    elif isinstance(obj, ObjectId):
        return str(obj)
    elif isinstance(obj, datetime):
        return obj.isoformat()
    else:
        return obj

# ============================================================================
# Audit Logging
# ============================================================================

async def create_audit_log(
    user_id: str,
    action: str,
    resource: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None
):
    """Create an audit log entry"""
    try:
        collection = get_audit_logs_collection()
        log_entry = {
            "user_id": user_id,
            "action": action,
            "resource": resource,
            "resource_id": resource_id,
            "details": details or {},
            "ip_address": ip_address,
            "user_agent": user_agent,
            "timestamp": datetime.utcnow()
        }
        await collection.insert_one(log_entry)
    except Exception as e:
        logger.error(f"Failed to create audit log: {str(e)}")

# ============================================================================
# Notification Functions
# ============================================================================

async def create_notification(
    user_id: str,
    title: str,
    message: str,
    notification_type: str = "info",
    data: Optional[Dict] = None
):
    """Create a notification for a user"""
    try:
        collection = get_notifications_collection()
        notification = {
            "user_id": user_id,
            "title": title,
            "message": message,
            "type": notification_type,
            "data": data or {},
            "is_read": False,
            "created_at": datetime.utcnow()
        }
        result = await collection.insert_one(notification)
        
        # Also publish to Redis for real-time notifications
        redis_client = get_redis_client()
        if redis_client:
            await redis_client.publish(
                f"notifications:{user_id}",
                json.dumps({
                    "id": str(result.inserted_id),
                    **notification
                }, default=str)
            )
        
        return str(result.inserted_id)
    except Exception as e:
        logger.error(f"Failed to create notification: {str(e)}")
        return None

# ============================================================================
# Cache Functions
# ============================================================================

async def cache_get(key: str) -> Optional[str]:
    """Get value from cache"""
    try:
        redis_client = get_redis_client()
        if redis_client:
            return await redis_client.get(key)
    except Exception as e:
        logger.error(f"Cache get error: {str(e)}")
    return None

async def cache_set(key: str, value: str, expire_seconds: int = 300):
    """Set value in cache with expiration"""
    try:
        redis_client = get_redis_client()
        if redis_client:
            await redis_client.setex(key, expire_seconds, value)
    except Exception as e:
        logger.error(f"Cache set error: {str(e)}")

async def cache_delete(key: str):
    """Delete value from cache"""
    try:
        redis_client = get_redis_client()
        if redis_client:
            await redis_client.delete(key)
    except Exception as e:
        logger.error(f"Cache delete error: {str(e)}")

async def cache_delete_pattern(pattern: str):
    """Delete all keys matching pattern"""
    try:
        redis_client = get_redis_client()
        if redis_client:
            keys = await redis_client.keys(pattern)
            if keys:
                await redis_client.delete(*keys)
    except Exception as e:
        logger.error(f"Cache delete pattern error: {str(e)}")

# ============================================================================
# File Upload Functions
# ============================================================================

async def save_upload_file(upload_file, destination: str) -> str:
    """Save uploaded file to disk"""
    import aiofiles
    import os
    
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    
    async with aiofiles.open(destination, 'wb') as out_file:
        content = await upload_file.read()
        await out_file.write(content)
    
    return destination

def generate_file_name(original_filename: str, prefix: str = "") -> str:
    """Generate unique filename"""
    import uuid
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    extension = original_filename.split(".")[-1] if "." in original_filename else ""
    
    if prefix:
        return f"{prefix}_{timestamp}_{unique_id}.{extension}"
    return f"{timestamp}_{unique_id}.{extension}"

# ============================================================================
# Date/Time Helper Functions
# ============================================================================

def get_current_time() -> datetime:
    """Get current UTC time"""
    return datetime.utcnow()

def format_datetime(dt: datetime, format: str = "%Y-%m-%d %H:%M:%S") -> str:
    """Format datetime to string"""
    return dt.strftime(format)

def parse_datetime(date_str: str, format: str = "%Y-%m-%d") -> datetime:
    """Parse string to datetime"""
    return datetime.strptime(date_str, format)

def get_financial_year(date: datetime) -> str:
    """Get financial year for a given date"""
    year = date.year
    if date.month >= 4:  # April to March
        return f"{year}-{year + 1}"
    else:
        return f"{year - 1}-{year}"

# ============================================================================
# Data Validation Functions
# ============================================================================

def validate_email(email: str) -> bool:
    """Validate email format"""
    import re
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return re.match(pattern, email) is not None

def validate_phone(phone: str) -> bool:
    """Validate phone number format"""
    import re
    pattern = r"^\+?1?\d{9,15}$"
    return re.match(pattern, phone) is not None

def validate_pincode(pincode: str) -> bool:
    """Validate pincode format"""
    import re
    pattern = r"^\d{6}$"
    return re.match(pattern, pincode) is not None

# ============================================================================
# Pagination Helper
# ============================================================================

def get_pagination_metadata(
    total_count: int,
    page: int,
    limit: int
) -> Dict[str, Any]:
    """Generate pagination metadata"""
    total_pages = (total_count + limit - 1) // limit
    has_next = page < total_pages
    has_prev = page > 1
    
    return {
        "page": page,
        "limit": limit,
        "totalCount": total_count,
        "totalPages": total_pages,
        "hasNext": has_next,
        "hasPrev": has_prev,
        "nextPage": page + 1 if has_next else None,
        "prevPage": page - 1 if has_prev else None
    }

# ============================================================================
# Pydantic Models for Authentication
# ============================================================================

from pydantic import BaseModel, Field, EmailStr
from typing import Optional

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None

class UserInDB(BaseModel):
    id: str = Field(alias="_id")
    email: EmailStr
    name: str
    role: str
    department: Optional[str] = None
    employee_id: Optional[str] = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    
    class Config:
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda dt: dt.isoformat()
        }

# ============================================================================
# Initialize function for startup
# ============================================================================

async def initialize_utils():
    """Initialize all utility connections"""
    await connect_to_mongo()
    await connect_to_redis()
    logger.info("All utility connections initialized")

async def close_utils():
    """Close all utility connections"""
    await close_mongo_connection()
    await close_redis_connection()
    logger.info("All utility connections closed")