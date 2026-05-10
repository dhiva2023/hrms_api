import json
import os
import io
import uuid
import logging
import csv
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Request, UploadFile, File, Form, Body, Depends
from fastapi.responses import JSONResponse, StreamingResponse
from bson import ObjectId
from pymongo.collection import Collection
from PIL import Image

# Import your MongoDB collections
from signup.utils import trial_collection
from .models import AssetBase, AssetResponse, AssetRequest, AssetRequestResponse
from .utils import get_assets_collection, get_asset_requests_collection
from envconfig.settings import get_settings

settings = get_settings()
router = APIRouter()
logger = logging.getLogger(__name__)

# ============================
# S3 Configuration (Same as organization)
# ============================
S3_ACCESS_KEY = settings.S3_ACCESS_KEY
S3_SECRET_KEY = settings.S3_SECRET_KEY
S3_BUCKET_NAME = settings.S3_BUCKET_NAME
S3_ENDPOINT_URL = settings.S3_ENDPOINT_URL
S3_TENANT_ID = settings.S3_TENANT_ID
S3_UPLOAD_DIR = settings.S3_UPLOAD_DIR

# Initialize S3 (same as organization)
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

s3_client = None
S3_AVAILABLE = False

if S3_ACCESS_KEY and S3_SECRET_KEY:
    try:
        s3_client = boto3.client(
            's3',
            endpoint_url=S3_ENDPOINT_URL,
            aws_access_key_id=S3_ACCESS_KEY,
            aws_secret_access_key=S3_SECRET_KEY,
            config=Config(
                signature_version='s3',
                s3={'addressing_style': 'path'},
                connect_timeout=30,
                read_timeout=30,
            )
        )
        # Test connection
        s3_client.list_buckets()
        S3_AVAILABLE = True
        logger.info("✅ S3 storage connected for assets module")
    except Exception as e:
        logger.error(f"❌ S3 initialization failed for assets: {str(e)}")
        S3_AVAILABLE = False

# ============================
# Helper Functions
# ============================

def serialize_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Convert MongoDB document to JSON serializable format"""
    if not doc:
        return {}
    
    # Convert ObjectId to string
    if "_id" in doc:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
    
    # Convert datetime objects to ISO format
    for key, value in doc.items():
        if isinstance(value, datetime):
            doc[key] = value.isoformat()
        elif isinstance(value, ObjectId):
            doc[key] = str(value)
    
    return doc

def generate_asset_id(category: str) -> str:
    """Generate a unique asset ID based on category"""
    prefix = {
        "laptop": "LAP",
        "monitor": "MON",
        "mobile": "MOB",
        "accessories": "ACC",
        "network": "NET",
        "software": "SW",
        "printer": "PRN",
        "other": "AST"
    }.get(category.lower(), "AST")
    
    timestamp = datetime.now().strftime("%y%m%d")
    unique_id = uuid.uuid4().hex[:6].upper()
    return f"{prefix}-{timestamp}-{unique_id}"

def validate_asset_data(data: Dict[str, Any]) -> None:
    """Validate asset data before saving"""
    required_fields = ["name", "category", "status"]
    for field in required_fields:
        if not data.get(field):
            raise HTTPException(status_code=400, detail=f"{field} is required")
    
    # Validate category
    valid_categories = ["laptop", "monitor", "mobile", "accessories", 
                       "network", "software", "printer", "other"]
    if data["category"].lower() not in valid_categories:
        raise HTTPException(status_code=400, detail=f"Invalid category. Must be one of: {valid_categories}")
    
    # Validate status
    valid_statuses = ["Active", "Inactive", "Maintenance", "Assigned", "Available"]
    if data["status"] not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

# ============================
# Asset Management Endpoints
# ============================

@router.get("/health")
async def health_check():
    """Health check endpoint for assets module"""
    return {
        "status": "healthy",
        "module": "assets",
        "timestamp": datetime.utcnow().isoformat(),
        "s3_available": S3_AVAILABLE
    }

@router.get("/categories")
async def get_asset_categories():
    """Get all asset categories with counts"""
    collection = get_assets_collection()
    
    # Aggregate to get counts per category
    pipeline = [
        {"$group": {
            "_id": "$category",
            "count": {"$sum": 1},
            "available": {
                "$sum": {"$cond": [{"$eq": ["$status", "Available"]}, 1, 0]}
            },
            "assigned": {
                "$sum": {"$cond": [{"$eq": ["$status", "Assigned"]}, 1, 0]}
            },
            "maintenance": {
                "$sum": {"$cond": [{"$eq": ["$status", "Maintenance"]}, 1, 0]}
            }
        }},
        {"$sort": {"_id": 1}}
    ]
    
    results = await collection.aggregate(pipeline).to_list(length=100)
    
    categories = []
    for item in results:
        categories.append({
            "id": item["_id"],
            "name": item["_id"].capitalize(),
            "count": item["count"],
            "available": item["available"],
            "assigned": item["assigned"],
            "maintenance": item["maintenance"]
        })
    
    return categories

@router.get("/stats")
async def get_asset_stats(
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Get asset statistics for dashboard"""
    collection = get_assets_collection()
    
    # Base filter for tenant
    base_filter = {"domain_id": domain_id}
    
    # Get all assets
    all_assets = await collection.find(base_filter).to_list(length=10000)
    
    # Calculate stats
    total = len(all_assets)
    active = sum(1 for a in all_assets if a.get("status") == "Active")
    inactive = sum(1 for a in all_assets if a.get("status") == "Inactive")
    maintenance = sum(1 for a in all_assets if a.get("status") == "Maintenance")
    assigned = sum(1 for a in all_assets if a.get("status") == "Assigned")
    available = sum(1 for a in all_assets if a.get("status") == "Available")
    high_priority = sum(1 for a in all_assets if a.get("priority") == "high")
    
    # Assets assigned to this user
    my_assets = await collection.find({
        **base_filter,
        "assigned_to_email": email,
        "status": "Assigned"
    }).to_list(length=1000)
    
    return {
        "total": total,
        "active": active,
        "inactive": inactive,
        "maintenance": maintenance,
        "assigned": assigned,
        "available": available,
        "high_priority": high_priority,
        "my_assets_count": len(my_assets),
        "my_assets": [serialize_document(a) for a in my_assets]
    }

@router.get("/")
async def get_assets(
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status"),
    category: Optional[str] = Query(None, description="Filter by category"),
    priority: Optional[str] = Query(None, description="Filter by priority"),
    search: Optional[str] = Query(None, description="Search query"),
    assigned_to: Optional[str] = Query(None, description="Filter by assigned user"),
    sort_by: str = Query("created_at", description="Sort field"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)"),
    export: bool = Query(False, description="Export to CSV")
):
    """Get assets with pagination, filtering, and search"""
    logger.info(f"📦 Fetching assets for domain: {domain_id}, email: {email}")
    
    collection = get_assets_collection()
    
    # Build filter
    filter_dict = {"domain_id": domain_id}
    
    if status and status != "All":
        filter_dict["status"] = status
    
    if category and category != "all":
        filter_dict["category"] = category
    
    if priority and priority != "All":
        filter_dict["priority"] = priority
    
    if assigned_to:
        filter_dict["assigned_to_email"] = assigned_to
    
    if search:
        filter_dict["$or"] = [
            {"asset_id": {"$regex": search, "$options": "i"}},
            {"name": {"$regex": search, "$options": "i"}},
            {"serial_number": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}}
        ]
    
    # Get total count
    total_count = await collection.count_documents(filter_dict)
    
    # Build sort
    sort_direction = -1 if sort_order == "desc" else 1
    
    # Get paginated results
    skip = (page - 1) * limit
    cursor = collection.find(filter_dict).sort(sort_by, sort_direction).skip(skip).limit(limit)
    
    assets = await cursor.to_list(length=limit)
    
    # Serialize documents
    serialized_assets = [serialize_document(asset) for asset in assets]
    
    # Handle export
    if export:
        return await export_assets_to_csv(serialized_assets, filter_dict)
    
    return {
        "assets": serialized_assets,
        "total_count": total_count,
        "page": page,
        "limit": limit,
        "total_pages": (total_count + limit - 1) // limit,
        "filters_applied": {
            "status": status,
            "category": category,
            "priority": priority,
            "search": search
        }
    }

async def export_assets_to_csv(assets: List[Dict], filters: Dict) -> StreamingResponse:
    """Export assets to CSV file"""
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write headers
    writer.writerow([
        "Asset ID", "Name", "Category", "Status", "Serial Number",
        "Assigned To", "Department", "Location", "Purchase Date",
        "Warranty Expiry", "Condition", "Value", "Priority"
    ])
    
    # Write data
    for asset in assets:
        writer.writerow([
            asset.get("asset_id", ""),
            asset.get("name", ""),
            asset.get("category", ""),
            asset.get("status", ""),
            asset.get("serial_number", ""),
            asset.get("assigned_to_name", ""),
            asset.get("department", ""),
            asset.get("location", ""),
            asset.get("purchase_date", ""),
            asset.get("warranty_expiry", ""),
            asset.get("condition", ""),
            asset.get("value", 0),
            asset.get("priority", "")
        ])
    
    # Prepare response
    output.seek(0)
    filename = f"assets-export-{datetime.now().strftime('%Y%m%d-%H%M%S')}.csv"
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/{asset_id}")
async def get_asset(
    asset_id: str,
    domain_id: str = Query(..., description="Domain ID")
):
    """Get a single asset by ID"""
    collection = get_assets_collection()
    
    try:
        # Try to find by ObjectId
        if ObjectId.is_valid(asset_id):
            asset = await collection.find_one({
                "_id": ObjectId(asset_id),
                "domain_id": domain_id
            })
        else:
            # Try by asset_id field
            asset = await collection.find_one({
                "asset_id": asset_id,
                "domain_id": domain_id
            })
        
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        
        return serialize_document(asset)
        
    except Exception as e:
        logger.error(f"Error fetching asset {asset_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch asset: {str(e)}")

@router.post("/")
async def create_asset(
    request: Request,
    asset_data: dict = Body(...)
):
    """Create a new asset"""
    logger.info("➕ Creating new asset")
    
    # Extract tenant info
    email = asset_data.get("email")
    domain_id = asset_data.get("domain_id")
    created_by = asset_data.get("created_by", email)
    
    if not email or not domain_id:
        raise HTTPException(status_code=400, detail="email and domain_id are required")
    
    # Validate asset data
    validate_asset_data(asset_data)
    
    # Generate asset ID if not provided
    if not asset_data.get("asset_id"):
        asset_data["asset_id"] = generate_asset_id(asset_data["category"])
    
    collection = get_assets_collection()
    
    # Check if asset with same ID already exists
    existing = await collection.find_one({
        "$or": [
            {"asset_id": asset_data["asset_id"]},
            {"serial_number": asset_data.get("serial_number")} if asset_data.get("serial_number") else {}
        ],
        "domain_id": domain_id
    })
    
    if existing:
        if existing.get("asset_id") == asset_data["asset_id"]:
            raise HTTPException(status_code=400, detail=f"Asset ID {asset_data['asset_id']} already exists")
        if asset_data.get("serial_number") and existing.get("serial_number") == asset_data["serial_number"]:
            raise HTTPException(status_code=400, detail=f"Serial number {asset_data['serial_number']} already exists")
    
    # Add metadata
    now = datetime.utcnow()
    asset_data.update({
        "created_at": now,
        "updated_at": now,
        "created_by": created_by,
        "email": email,
        "domain_id": domain_id,
        "history": [{
            "action": "created",
            "timestamp": now,
            "user": created_by,
            "details": "Asset created"
        }]
    })
    
    # Insert into database
    result = await collection.insert_one(asset_data)
    asset_data["id"] = str(result.inserted_id)
    
    logger.info(f"✅ Asset created: {asset_data['asset_id']}")
    
    return {
        "status": "success",
        "message": "Asset created successfully",
        "asset": serialize_document(asset_data)
    }

@router.put("/{asset_id}")
async def update_asset(
    asset_id: str,
    asset_data: dict = Body(...),
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Update an existing asset"""
    logger.info(f"📝 Updating asset: {asset_id}")
    
    collection = get_assets_collection()
    
    # Find the asset
    asset = await collection.find_one({
        "_id": ObjectId(asset_id),
        "domain_id": domain_id
    })
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Remove fields that shouldn't be updated
    asset_data.pop("_id", None)
    asset_data.pop("id", None)
    asset_data.pop("created_at", None)
    asset_data.pop("domain_id", None)
    
    # Add history entry
    changes = []
    for key, value in asset_data.items():
        if key in asset and asset[key] != value:
            changes.append(f"{key}: {asset[key]} → {value}")
    
    # Update metadata
    now = datetime.utcnow()
    asset_data["updated_at"] = now
    
    if changes:
        history_entry = {
            "action": "updated",
            "timestamp": now,
            "user": email,
            "details": f"Updated: {', '.join(changes[:3])}" + ("..." if len(changes) > 3 else "")
        }
        
        # Append to history array
        history = asset.get("history", [])
        history.append(history_entry)
        asset_data["history"] = history
    
    # Update in database
    await collection.update_one(
        {"_id": ObjectId(asset_id)},
        {"$set": asset_data}
    )
    
    # Get updated asset
    updated = await collection.find_one({"_id": ObjectId(asset_id)})
    
    logger.info(f"✅ Asset updated: {asset_id}")
    
    return {
        "status": "success",
        "message": "Asset updated successfully",
        "asset": serialize_document(updated)
    }

@router.delete("/{asset_id}")
async def delete_asset(
    asset_id: str,
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Delete an asset (soft delete by default)"""
    logger.info(f"🗑️ Deleting asset: {asset_id}")
    
    collection = get_assets_collection()
    
    # Find the asset
    asset = await collection.find_one({
        "_id": ObjectId(asset_id),
        "domain_id": domain_id
    })
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Soft delete - mark as deleted
    now = datetime.utcnow()
    await collection.update_one(
        {"_id": ObjectId(asset_id)},
        {
            "$set": {
                "status": "Deleted",
                "deleted_at": now,
                "deleted_by": email,
                "updated_at": now
            }
        }
    )
    
    logger.info(f"✅ Asset deleted: {asset_id}")
    
    return {
        "status": "success",
        "message": "Asset deleted successfully"
    }

# ============================
# Asset Request Endpoints
# ============================

@router.post("/request")
async def create_asset_request(
    request_data: dict = Body(...)
):
    """Create a new asset request"""
    logger.info("📋 Creating asset request")
    
    email = request_data.get("email")
    domain_id = request_data.get("domain_id")
    requested_by = request_data.get("requested_by", email)
    department = request_data.get("department")
    assets = request_data.get("assets", [])
    justification = request_data.get("justification")
    priority = request_data.get("priority", "medium")
    urgency = request_data.get("urgency", "normal")
    
    if not email or not domain_id:
        raise HTTPException(status_code=400, detail="email and domain_id are required")
    
    if not assets or len(assets) == 0:
        raise HTTPException(status_code=400, detail="At least one asset must be requested")
    
    if not justification:
        raise HTTPException(status_code=400, detail="Justification is required")
    
    # Generate request ID
    request_id = f"REQ-{datetime.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    
    # Get assets collection to verify availability
    assets_collection = get_assets_collection()
    
    # Process each requested asset
    processed_assets = []
    for item in assets:
        asset_id = item.get("assetId")
        quantity = item.get("quantity", 1)
        
        # Find the asset
        asset = await assets_collection.find_one({
            "_id": ObjectId(asset_id),
            "domain_id": domain_id
        })
        
        if not asset:
            raise HTTPException(status_code=404, detail=f"Asset with ID {asset_id} not found")
        
        # Check availability
        if asset.get("status") not in ["Available", "Active"]:
            raise HTTPException(
                status_code=400, 
                detail=f"Asset {asset.get('name')} is not available (status: {asset.get('status')})"
            )
        
        processed_assets.append({
            "asset_id": str(asset["_id"]),
            "asset_uuid": asset.get("asset_id"),
            "name": asset.get("name"),
            "category": asset.get("category"),
            "quantity": quantity,
            "status_at_request": asset.get("status")
        })
    
    # Create request document
    now = datetime.utcnow()
    request_doc = {
        "request_id": request_id,
        "email": email,
        "domain_id": domain_id,
        "requested_by": requested_by,
        "requested_by_name": request_data.get("requested_by_name", requested_by),
        "department": department,
        "assets": processed_assets,
        "total_items": sum(item.get("quantity", 1) for item in assets),
        "justification": justification,
        "priority": priority,
        "urgency": urgency,
        "status": "Pending",
        "created_at": now,
        "updated_at": now,
        "history": [{
            "action": "created",
            "timestamp": now,
            "user": email,
            "details": f"Asset request created with {len(assets)} items"
        }]
    }
    
    # Save to database
    requests_collection = get_asset_requests_collection()
    result = await requests_collection.insert_one(request_doc)
    request_doc["id"] = str(result.inserted_id)
    
    logger.info(f"✅ Asset request created: {request_id}")
    
    return {
        "status": "success",
        "message": "Asset request submitted successfully",
        "request_id": request_id,
        "request": serialize_document(request_doc)
    }

@router.get("/requests")
async def get_asset_requests(
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID"),
    status: Optional[str] = Query(None, description="Filter by status"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100)
):
    """Get asset requests for a user"""
    collection = get_asset_requests_collection()
    
    filter_dict = {
        "email": email,
        "domain_id": domain_id
    }
    
    if status:
        filter_dict["status"] = status
    
    # Get total count
    total_count = await collection.count_documents(filter_dict)
    
    # Get paginated results
    skip = (page - 1) * limit
    cursor = collection.find(filter_dict).sort("created_at", -1).skip(skip).limit(limit)
    
    requests = await cursor.to_list(length=limit)
    
    return {
        "requests": [serialize_document(req) for req in requests],
        "total_count": total_count,
        "page": page,
        "limit": limit,
        "total_pages": (total_count + limit - 1) // limit
    }

@router.get("/requests/{request_id}")
async def get_asset_request(
    request_id: str,
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Get a single asset request"""
    collection = get_asset_requests_collection()
    
    request = await collection.find_one({
        "$or": [
            {"_id": ObjectId(request_id) if ObjectId.is_valid(request_id) else None},
            {"request_id": request_id}
        ],
        "email": email,
        "domain_id": domain_id
    })
    
    if not request:
        raise HTTPException(status_code=404, detail="Asset request not found")
    
    return serialize_document(request)

@router.patch("/requests/{request_id}/cancel")
async def cancel_asset_request(
    request_id: str,
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID"),
    reason: Optional[str] = Body(None)
):
    """Cancel a pending asset request"""
    collection = get_asset_requests_collection()
    
    # Find the request
    request = await collection.find_one({
        "_id": ObjectId(request_id),
        "email": email,
        "domain_id": domain_id
    })
    
    if not request:
        raise HTTPException(status_code=404, detail="Asset request not found")
    
    if request.get("status") != "Pending":
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot cancel request with status: {request.get('status')}"
        )
    
    # Update status
    now = datetime.utcnow()
    history_entry = {
        "action": "cancelled",
        "timestamp": now,
        "user": email,
        "details": f"Request cancelled by user" + (f": {reason}" if reason else "")
    }
    
    history = request.get("history", [])
    history.append(history_entry)
    
    await collection.update_one(
        {"_id": ObjectId(request_id)},
        {
            "$set": {
                "status": "Cancelled",
                "updated_at": now,
                "cancelled_at": now,
                "cancelled_by": email,
                "cancellation_reason": reason,
                "history": history
            }
        }
    )
    
    logger.info(f"✅ Asset request cancelled: {request_id}")
    
    return {
        "status": "success",
        "message": "Asset request cancelled successfully"
    }

# ============================
# Asset Assignment Endpoints
# ============================

@router.post("/{asset_id}/assign")
async def assign_asset(
    asset_id: str,
    assignment_data: dict = Body(...),
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Assign an asset to a user"""
    logger.info(f"📌 Assigning asset {asset_id}")
    
    collection = get_assets_collection()
    
    # Find the asset
    asset = await collection.find_one({
        "_id": ObjectId(asset_id),
        "domain_id": domain_id
    })
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Check if asset can be assigned
    if asset.get("status") not in ["Available", "Active"]:
        raise HTTPException(
            status_code=400,
            detail=f"Asset cannot be assigned (status: {asset.get('status')})"
        )
    
    assigned_to_email = assignment_data.get("assigned_to_email")
    assigned_to_name = assignment_data.get("assigned_to_name")
    assigned_by = assignment_data.get("assigned_by", email)
    notes = assignment_data.get("notes", "")
    
    if not assigned_to_email:
        raise HTTPException(status_code=400, detail="assigned_to_email is required")
    
    # Update asset
    now = datetime.utcnow()
    history_entry = {
        "action": "assigned",
        "timestamp": now,
        "user": email,
        "details": f"Assigned to {assigned_to_name or assigned_to_email}",
        "notes": notes
    }
    
    history = asset.get("history", [])
    history.append(history_entry)
    
    await collection.update_one(
        {"_id": ObjectId(asset_id)},
        {
            "$set": {
                "status": "Assigned",
                "assigned_to_email": assigned_to_email,
                "assigned_to_name": assigned_to_name,
                "assigned_by": assigned_by,
                "assigned_at": now,
                "updated_at": now,
                "history": history
            }
        }
    )
    
    logger.info(f"✅ Asset {asset_id} assigned to {assigned_to_email}")
    
    return {
        "status": "success",
        "message": f"Asset assigned to {assigned_to_name or assigned_to_email}",
        "asset_id": asset_id
    }

@router.post("/{asset_id}/return")
async def return_asset(
    asset_id: str,
    return_data: dict = Body(...),
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Return an assigned asset"""
    logger.info(f"↩️ Returning asset {asset_id}")
    
    collection = get_assets_collection()
    
    # Find the asset
    asset = await collection.find_one({
        "_id": ObjectId(asset_id),
        "domain_id": domain_id
    })
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Check if asset is assigned
    if asset.get("status") != "Assigned":
        raise HTTPException(
            status_code=400,
            detail=f"Asset is not assigned (status: {asset.get('status')})"
        )
    
    # Verify user is the one returning
    if asset.get("assigned_to_email") != email:
        raise HTTPException(
            status_code=403,
            detail="You can only return assets assigned to you"
        )
    
    condition = return_data.get("condition", "Good")
    notes = return_data.get("notes", "")
    
    # Update asset
    now = datetime.utcnow()
    history_entry = {
        "action": "returned",
        "timestamp": now,
        "user": email,
        "details": f"Asset returned in {condition} condition",
        "notes": notes
    }
    
    history = asset.get("history", [])
    history.append(history_entry)
    
    await collection.update_one(
        {"_id": ObjectId(asset_id)},
        {
            "$set": {
                "status": "Available",
                "condition": condition,
                "returned_at": now,
                "returned_by": email,
                "updated_at": now,
                "history": history
            },
            "$unset": {
                "assigned_to_email": "",
                "assigned_to_name": "",
                "assigned_by": "",
                "assigned_at": ""
            }
        }
    )
    
    logger.info(f"✅ Asset {asset_id} returned")
    
    return {
        "status": "success",
        "message": "Asset returned successfully",
        "asset_id": asset_id
    }

# ============================
# Maintenance Endpoints
# ============================

@router.post("/{asset_id}/maintenance")
async def report_maintenance(
    asset_id: str,
    maintenance_data: dict = Body(...),
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Report an asset for maintenance"""
    logger.info(f"🔧 Reporting maintenance for asset {asset_id}")
    
    collection = get_assets_collection()
    
    # Find the asset
    asset = await collection.find_one({
        "_id": ObjectId(asset_id),
        "domain_id": domain_id
    })
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    issue = maintenance_data.get("issue")
    priority = maintenance_data.get("priority", "medium")
    
    if not issue:
        raise HTTPException(status_code=400, detail="Issue description is required")
    
    # Update asset
    now = datetime.utcnow()
    maintenance_id = f"MNT-{datetime.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    
    history_entry = {
        "action": "maintenance_requested",
        "timestamp": now,
        "user": email,
        "details": f"Maintenance requested: {issue}",
        "priority": priority,
        "maintenance_id": maintenance_id
    }
    
    history = asset.get("history", [])
    history.append(history_entry)
    
    # Add to maintenance records
    maintenance_records = asset.get("maintenance_records", [])
    maintenance_records.append({
        "maintenance_id": maintenance_id,
        "reported_by": email,
        "reported_at": now,
        "issue": issue,
        "priority": priority,
        "status": "Pending"
    })
    
    await collection.update_one(
        {"_id": ObjectId(asset_id)},
        {
            "$set": {
                "status": "Maintenance" if asset.get("status") != "Assigned" else asset.get("status"),
                "updated_at": now,
                "history": history,
                "maintenance_records": maintenance_records,
                "last_maintenance_request": now,
                "current_maintenance_issue": issue
            }
        }
    )
    
    logger.info(f"✅ Maintenance reported for asset {asset_id}")
    
    return {
        "status": "success",
        "message": "Maintenance request submitted",
        "maintenance_id": maintenance_id,
        "asset_id": asset_id
    }

# ============================


@router.get("/maintenance/upcoming")
async def get_upcoming_maintenance(
    domain_id: str = Query(..., description="Domain ID"),
    days: int = Query(30, ge=1, le=365, description="Days ahead to check")
):
    """Get assets requiring maintenance in the next X days"""
    collection = get_assets_collection()
    
    # Calculate date range
    now = datetime.utcnow()
    end_date = now + timedelta(days=days)
    
    # Find assets with upcoming maintenance
    pipeline = [
        {"$match": {
            "domain_id": domain_id,
            "next_maintenance": {"$exists": True, "$ne": ""}
        }},
        {"$addFields": {
            "next_maintenance_date": {"$dateFromString": {
                "dateString": "$next_maintenance",
                "onError": None,
                "onNull": None
            }}
        }},
        {"$match": {
            "next_maintenance_date": {
                "$gte": now,
                "$lte": end_date
            }
        }},
        {"$sort": {"next_maintenance_date": 1}}
    ]
    
    assets = await collection.aggregate(pipeline).to_list(length=1000)
    
    return {
        "assets": [serialize_document(asset) for asset in assets],
        "count": len(assets),
        "period_days": days,
        "from_date": now.isoformat(),
        "to_date": end_date.isoformat()
    }

# ============================
# Bulk Operations
# ============================

@router.post("/bulk/create")
async def bulk_create_assets(
    assets_data: List[dict] = Body(...),
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Create multiple assets at once"""
    logger.info(f"📦 Bulk creating {len(assets_data)} assets")
    
    if len(assets_data) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 assets per bulk operation")
    
    collection = get_assets_collection()
    now = datetime.utcnow()
    
    created_assets = []
    errors = []
    
    for idx, asset_data in enumerate(assets_data):
        try:
            # Add tenant info
            asset_data["email"] = email
            asset_data["domain_id"] = domain_id
            asset_data["created_by"] = email
            asset_data["created_at"] = now
            asset_data["updated_at"] = now
            
            # Generate asset ID if not provided
            if not asset_data.get("asset_id"):
                asset_data["asset_id"] = generate_asset_id(asset_data.get("category", "other"))
            
            # Validate
            validate_asset_data(asset_data)
            
            # Add history
            asset_data["history"] = [{
                "action": "bulk_created",
                "timestamp": now,
                "user": email,
                "details": f"Asset created in bulk operation (item {idx + 1})"
            }]
            
            # Insert
            result = await collection.insert_one(asset_data)
            asset_data["id"] = str(result.inserted_id)
            created_assets.append(asset_data)
            
        except Exception as e:
            errors.append({
                "index": idx,
                "asset": asset_data.get("name", "Unknown"),
                "error": str(e)
            })
    
    return {
        "status": "success" if not errors else "partial",
        "message": f"Created {len(created_assets)} assets, {len(errors)} errors",
        "created_assets": created_assets,
        "errors": errors
    }

@router.post("/bulk/assign")
async def bulk_assign_assets(
    assignment_data: dict = Body(...),
    email: str = Query(..., description="User email"),
    domain_id: str = Query(..., description="Domain ID")
):
    """Assign multiple assets at once"""
    asset_ids = assignment_data.get("asset_ids", [])
    assigned_to_email = assignment_data.get("assigned_to_email")
    assigned_to_name = assignment_data.get("assigned_to_name")
    
    if not asset_ids:
        raise HTTPException(status_code=400, detail="asset_ids is required")
    
    if not assigned_to_email:
        raise HTTPException(status_code=400, detail="assigned_to_email is required")
    
    if len(asset_ids) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 assets per bulk operation")
    
    collection = get_assets_collection()
    now = datetime.utcnow()
    
    updated_count = 0
    failed_assets = []
    
    for asset_id in asset_ids:
        try:
            # Find asset
            asset = await collection.find_one({
                "_id": ObjectId(asset_id),
                "domain_id": domain_id
            })
            
            if not asset:
                failed_assets.append({"id": asset_id, "reason": "Asset not found"})
                continue
            
            # Check if assignable
            if asset.get("status") not in ["Available", "Active"]:
                failed_assets.append({
                    "id": asset_id, 
                    "name": asset.get("name"),
                    "reason": f"Asset not available (status: {asset.get('status')})"
                })
                continue
            
            # Update
            history_entry = {
                "action": "bulk_assigned",
                "timestamp": now,
                "user": email,
                "details": f"Bulk assigned to {assigned_to_name or assigned_to_email}"
            }
            
            history = asset.get("history", [])
            history.append(history_entry)
            
            await collection.update_one(
                {"_id": ObjectId(asset_id)},
                {
                    "$set": {
                        "status": "Assigned",
                        "assigned_to_email": assigned_to_email,
                        "assigned_to_name": assigned_to_name,
                        "assigned_by": email,
                        "assigned_at": now,
                        "updated_at": now,
                        "history": history
                    }
                }
            )
            
            updated_count += 1
            
        except Exception as e:
            failed_assets.append({"id": asset_id, "reason": str(e)})
    
    return {
        "status": "success",
        "message": f"Assigned {updated_count} of {len(asset_ids)} assets",
        "updated_count": updated_count,
        "failed_count": len(failed_assets),
        "failed_assets": failed_assets
    }

# ============================
# Reporting & Analytics
# ============================

@router.get("/analytics/dashboard")
async def get_asset_analytics(
    domain_id: str = Query(..., description="Domain ID"),
    period: str = Query("month", description="Period: day, week, month, year")
):
    """Get asset analytics for dashboard"""
    collection = get_assets_collection()
    
    # Base filter
    base_filter = {"domain_id": domain_id}
    
    # Get all assets
    all_assets = await collection.find(base_filter).to_list(length=10000)
    
    # Calculate date range
    now = datetime.utcnow()
    if period == "day":
        start_date = now - timedelta(days=1)
    elif period == "week":
        start_date = now - timedelta(weeks=1)
    elif period == "month":
        start_date = now - timedelta(days=30)
    elif period == "year":
        start_date = now - timedelta(days=365)
    else:
        start_date = now - timedelta(days=30)
    
    # Category distribution
    category_dist = {}
    for asset in all_assets:
        cat = asset.get("category", "other")
        if cat not in category_dist:
            category_dist[cat] = 0
        category_dist[cat] += 1
    
    # Status distribution
    status_dist = {}
    for asset in all_assets:
        status = asset.get("status", "Unknown")
        if status not in status_dist:
            status_dist[status] = 0
        status_dist[status] += 1
    
    # Recent activity
    recent_assets = []
    for asset in all_assets:
        history = asset.get("history", [])
        if history:
            last_action = history[-1]
            if last_action.get("timestamp", now) >= start_date:
                recent_assets.append({
                    "asset_id": asset.get("asset_id"),
                    "name": asset.get("name"),
                    "action": last_action.get("action"),
                    "timestamp": last_action.get("timestamp"),
                    "user": last_action.get("user")
                })
    
    # Sort recent by timestamp (newest first)
    recent_assets.sort(key=lambda x: x.get("timestamp", now), reverse=True)
    
    return {
        "total_assets": len(all_assets),
        "category_distribution": category_dist,
        "status_distribution": status_dist,
        "recent_activity": recent_assets[:20],  # Last 20 activities
        "period": period,
        "generated_at": now.isoformat()
    }

@router.get("/analytics/depreciation")
async def get_asset_depreciation(
    domain_id: str = Query(..., description="Domain ID"),
    category: Optional[str] = Query(None, description="Filter by category")
):
    """Calculate asset depreciation values"""
    collection = get_assets_collection()
    
    filter_dict = {"domain_id": domain_id}
    if category:
        filter_dict["category"] = category
    
    assets = await collection.find(filter_dict).to_list(length=10000)
    
    now = datetime.utcnow()
    total_value = 0
    depreciated_value = 0
    assets_by_age = {
        "<1 year": 0,
        "1-3 years": 0,
        "3-5 years": 0,
        ">5 years": 0
    }
    
    for asset in assets:
        value = asset.get("value", 0)
        total_value += value
        
        # Calculate age and depreciation
        purchase_date = asset.get("purchase_date")
        if purchase_date:
            try:
                p_date = datetime.fromisoformat(purchase_date.replace('Z', '+00:00'))
                age_years = (now - p_date).days / 365.25
                
                # Simple straight-line depreciation (5-year life)
                if age_years < 1:
                    assets_by_age["<1 year"] += 1
                    depreciation_rate = 0.2 * age_years  # 20% per year
                elif age_years < 3:
                    assets_by_age["1-3 years"] += 1
                    depreciation_rate = 0.2 * min(age_years, 5)
                elif age_years < 5:
                    assets_by_age["3-5 years"] += 1
                    depreciation_rate = 0.2 * min(age_years, 5)
                else:
                    assets_by_age[">5 years"] += 1
                    depreciation_rate = 1.0  # Fully depreciated
                
                current_value = value * (1 - depreciation_rate)
                depreciated_value += max(0, current_value)
            except:
                depreciated_value += value
        else:
            depreciated_value += value
    
    return {
        "total_original_value": total_value,
        "total_current_value": round(depreciated_value, 2),
        "depreciation_amount": round(total_value - depreciated_value, 2),
        "depreciation_percentage": round(((total_value - depreciated_value) / total_value * 100) if total_value > 0 else 0, 2),
        "assets_by_age": assets_by_age,
        "total_assets": len(assets)
    }

# ============================

@router.get("/export/report")
async def generate_asset_report(
    domain_id: str = Query(..., description="Domain ID"),
    format: str = Query("csv", description="Export format: csv or json"),
    include_history: bool = Query(False, description="Include asset history")
):
    """Generate comprehensive asset report"""
    collection = get_assets_collection()
    
    # Get all assets for this domain
    assets = await collection.find({"domain_id": domain_id}).to_list(length=10000)
    
    if format == "json":
        # Return JSON response
        serialized = [serialize_document(asset) for asset in assets]
        if not include_history:
            for asset in serialized:
                asset.pop("history", None)
        
        return {
            "generated_at": datetime.utcnow().isoformat(),
            "total_assets": len(serialized),
            "domain_id": domain_id,
            "assets": serialized
        }
    
    else:
        # Generate CSV
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write headers
        headers = [
            "Asset ID", "Name", "Category", "Status", "Serial Number",
            "Assigned To", "Department", "Location", "Purchase Date",
            "Warranty Expiry", "Condition", "Value", "Priority",
            "Last Maintenance", "Next Maintenance"
        ]
        
        if include_history:
            headers.append("History")
        
        writer.writerow(headers)
        
        # Write data
        for asset in assets:
            row = [
                asset.get("asset_id", ""),
                asset.get("name", ""),
                asset.get("category", ""),
                asset.get("status", ""),
                asset.get("serial_number", ""),
                asset.get("assigned_to_name", ""),
                asset.get("department", ""),
                asset.get("location", ""),
                asset.get("purchase_date", ""),
                asset.get("warranty_expiry", ""),
                asset.get("condition", ""),
                asset.get("value", 0),
                asset.get("priority", ""),
                asset.get("last_maintenance", ""),
                asset.get("next_maintenance", "")
            ]
            
            if include_history:
                history_summary = "; ".join([
                    f"{h.get('action')} at {h.get('timestamp')}" 
                    for h in asset.get("history", [])[-5:]  # Last 5 events
                ])
                row.append(history_summary)
            
            writer.writerow(row)
        
        output.seek(0)
        filename = f"asset-report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.csv"
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

# ============================
# Test Endpoints
# ============================

@router.get("/test")
async def test_endpoint():
    """Simple test endpoint to verify router is working"""
    return {
        "status": "working",
        "module": "assets-router",
        "timestamp": datetime.utcnow().isoformat(),
        "s3_available": S3_AVAILABLE,
        "endpoints": {
            "health": "/hrmsapi/selfservice/assets/health",
            "categories": "/hrmsapi/selfservice/assets/categories",
            "stats": "/hrmsapi/selfservice/assets/stats",
            "assets": "/hrmsapi/selfservice/assets/",
            "requests": "/hrmsapi/selfservice/assets/requests"
        }
    }

@router.post("/test/asset")
async def create_test_asset(
    email: str = Query(..., description="Test email"),
    domain_id: str = Query(..., description="Test domain ID")
):
    """Create a test asset for development"""
    
    test_asset = {
        "email": email,
        "domain_id": domain_id,
        "asset_id": generate_asset_id("laptop"),
        "name": f"Test Laptop {uuid.uuid4().hex[:4].upper()}",
        "category": "laptop",
        "status": "Available",
        "serial_number": f"SN-{uuid.uuid4().hex[:8].upper()}",
        "condition": "Excellent",
        "value": 1200,
        "priority": "medium",
        "purchase_date": (datetime.now() - timedelta(days=30)).isoformat(),
        "warranty_expiry": (datetime.now() + timedelta(days=335)).isoformat(),
        "description": "Test asset created via API"
    }
    
    collection = get_assets_collection()
    
    # Add metadata
    now = datetime.utcnow()
    test_asset.update({
        "created_at": now,
        "updated_at": now,
        "created_by": email,
        "history": [{
            "action": "test_created",
            "timestamp": now,
            "user": email,
            "details": "Test asset created"
        }]
    })
    
    result = await collection.insert_one(test_asset)
    test_asset["id"] = str(result.inserted_id)
    
    return {
        "status": "success",
        "message": "Test asset created",
        "asset": serialize_document(test_asset)
    }

