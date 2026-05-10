import os
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from envconfig.settings import get_settings

settings = get_settings()

# MongoDB Configuration (same as your reference)
MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

# Initialize MongoDB client
client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]

logger = logging.getLogger(__name__)

# ============================
# Collection Access Functions
# ============================

def get_assets_collection():
    """Return the 'assets' collection for asset management"""
    return db["assets"]

def get_asset_requests_collection():
    """Return the 'asset_requests' collection for asset requests"""
    return db["asset_requests"]

def get_asset_categories_collection():
    """Return the 'asset_categories' collection for predefined categories"""
    return db["asset_categories"]

def get_asset_maintenance_collection():
    """Return the 'asset_maintenance' collection for maintenance records"""
    return db["asset_maintenance"]

# ============================
# Index Creation Functions
# ============================

async def ensure_asset_indexes():
    """Create necessary indexes for assets collection"""
    assets_collection = get_assets_collection()
    
    # Check if indexes already exist (optional, create if not)
    existing_indexes = await assets_collection.index_information()
    
    # Define required indexes
    indexes = [
        {"key": [("asset_id", 1)], "name": "asset_id_1", "unique": True, "sparse": True},
        {"key": [("domain_id", 1)], "name": "domain_id_1"},
        {"key": [("email", 1)], "name": "email_1"},
        {"key": [("status", 1)], "name": "status_1"},
        {"key": [("category", 1)], "name": "category_1"},
        {"key": [("assigned_to_email", 1)], "name": "assigned_to_email_1"},
        {"key": [("created_at", -1)], "name": "created_at_-1"},
        {"key": [("domain_id", 1, "status", 1)], "name": "domain_id_1_status_1"},
        {"key": [("domain_id", 1, "category", 1)], "name": "domain_id_1_category_1"},
        {"key": [("domain_id", 1, "assigned_to_email", 1)], "name": "domain_id_1_assigned_to_email_1"},
    ]
    
    for index in indexes:
        index_name = index["name"]
        if index_name not in existing_indexes:
            try:
                await assets_collection.create_index(
                    index["key"],
                    name=index_name,
                    unique=index.get("unique", False),
                    sparse=index.get("sparse", False)
                )
                logger.info(f"✅ Created index: {index_name}")
            except Exception as e:
                logger.error(f"❌ Failed to create index {index_name}: {str(e)}")

async def ensure_asset_requests_indexes():
    """Create necessary indexes for asset requests collection"""
    requests_collection = get_asset_requests_collection()
    
    existing_indexes = await requests_collection.index_information()
    
    indexes = [
        {"key": [("request_id", 1)], "name": "request_id_1", "unique": True, "sparse": True},
        {"key": [("domain_id", 1)], "name": "domain_id_1"},
        {"key": [("email", 1)], "name": "email_1"},
        {"key": [("status", 1)], "name": "status_1"},
        {"key": [("created_at", -1)], "name": "created_at_-1"},
        {"key": [("domain_id", 1, "status", 1)], "name": "domain_id_1_status_1"},
        {"key": [("domain_id", 1, "email", 1)], "name": "domain_id_1_email_1"},
    ]
    
    for index in indexes:
        index_name = index["name"]
        if index_name not in existing_indexes:
            try:
                await requests_collection.create_index(
                    index["key"],
                    name=index_name,
                    unique=index.get("unique", False),
                    sparse=index.get("sparse", False)
                )
                logger.info(f"✅ Created index: {index_name}")
            except Exception as e:
                logger.error(f"❌ Failed to create index {index_name}: {str(e)}")

# ============================
# Initialization Function
# ============================

async def initialize_asset_collections():
    """Initialize all asset collections and create indexes"""
    logger.info("🔄 Initializing asset collections...")
    
    # Ensure collections exist by inserting a dummy document and deleting it
    # This creates the collection if it doesn't exist
    try:
        # Assets collection
        assets_collection = get_assets_collection()
        temp_id = await assets_collection.insert_one({"_temp": True, "created_at": datetime.utcnow()})
        await assets_collection.delete_one({"_id": temp_id.inserted_id})
        
        # Asset requests collection
        requests_collection = get_asset_requests_collection()
        temp_id = await requests_collection.insert_one({"_temp": True, "created_at": datetime.utcnow()})
        await requests_collection.delete_one({"_id": temp_id.inserted_id})
        
        # Asset categories collection
        categories_collection = get_asset_categories_collection()
        temp_id = await categories_collection.insert_one({"_temp": True, "created_at": datetime.utcnow()})
        await categories_collection.delete_one({"_id": temp_id.inserted_id})
        
        # Asset maintenance collection
        maintenance_collection = get_asset_maintenance_collection()
        temp_id = await maintenance_collection.insert_one({"_temp": True, "created_at": datetime.utcnow()})
        await maintenance_collection.delete_one({"_id": temp_id.inserted_id})
        
        logger.info("✅ Asset collections verified/created")
    except Exception as e:
        logger.error(f"❌ Failed to create asset collections: {str(e)}")
    
    # Create indexes
    await ensure_asset_indexes()
    await ensure_asset_requests_indexes()
    await ensure_asset_categories_indexes()
    await ensure_asset_maintenance_indexes()
    
    # Initialize default categories
    await initialize_default_categories()
    
    logger.info("✅ Asset collections initialized successfully")

async def ensure_asset_categories_indexes():
    """Create indexes for asset categories collection"""
    categories_collection = get_asset_categories_collection()
    existing_indexes = await categories_collection.index_information()
    
    indexes = [
        {"key": [("name", 1)], "name": "name_1", "unique": True},
        {"key": [("domain_id", 1)], "name": "domain_id_1"},
    ]
    
    for index in indexes:
        index_name = index["name"]
        if index_name not in existing_indexes:
            try:
                await categories_collection.create_index(
                    index["key"],
                    name=index_name,
                    unique=index.get("unique", False)
                )
            except Exception as e:
                logger.error(f"❌ Failed to create category index {index_name}: {str(e)}")

async def ensure_asset_maintenance_indexes():
    """Create indexes for maintenance collection"""
    maintenance_collection = get_asset_maintenance_collection()
    existing_indexes = await maintenance_collection.index_information()
    
    indexes = [
        {"key": [("maintenance_id", 1)], "name": "maintenance_id_1", "unique": True},
        {"key": [("asset_id", 1)], "name": "asset_id_1"},
        {"key": [("status", 1)], "name": "status_1"},
        {"key": [("scheduled_date", 1)], "name": "scheduled_date_1"},
    ]
    
    for index in indexes:
        index_name = index["name"]
        if index_name not in existing_indexes:
            try:
                await maintenance_collection.create_index(
                    index["key"],
                    name=index_name,
                    unique=index.get("unique", False)
                )
            except Exception as e:
                logger.error(f"❌ Failed to create maintenance index {index_name}: {str(e)}")

async def initialize_default_categories():
    """Initialize default asset categories"""
    categories_collection = get_asset_categories_collection()
    
    default_categories = [
        {
            "name": "laptop",
            "display_name": "Laptops",
            "icon": "Laptop",
            "description": "Desktop and portable computers",
            "color": "blue",
            "fields": ["serial_number", "processor", "ram", "storage"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "monitor",
            "display_name": "Monitors & Displays",
            "icon": "Monitor",
            "description": "External displays and screens",
            "color": "purple",
            "fields": ["serial_number", "size", "resolution"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "mobile",
            "display_name": "Mobile Devices",
            "icon": "Smartphone",
            "description": "Smartphones and tablets",
            "color": "amber",
            "fields": ["serial_number", "imei", "model"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "accessories",
            "display_name": "Accessories",
            "icon": "Headphones",
            "description": "Keyboards, mice, headsets",
            "color": "emerald",
            "fields": ["serial_number", "type"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "network",
            "display_name": "Network Equipment",
            "icon": "Wifi",
            "description": "Routers, switches, cables",
            "color": "cyan",
            "fields": ["serial_number", "mac_address", "model"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "software",
            "display_name": "Software & Licenses",
            "icon": "Cloud",
            "description": "Software licenses and tools",
            "color": "indigo",
            "fields": ["license_key", "version", "expiry_date"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "printer",
            "display_name": "Printers & Scanners",
            "icon": "Printer",
            "description": "Printing and scanning devices",
            "color": "pink",
            "fields": ["serial_number", "model", "type"],
            "is_active": True,
            "created_at": datetime.utcnow()
        },
        {
            "name": "other",
            "display_name": "Other Equipment",
            "icon": "Building",
            "description": "Miscellaneous office equipment",
            "color": "gray",
            "fields": ["serial_number"],
            "is_active": True,
            "created_at": datetime.utcnow()
        }
    ]
    
    for category in default_categories:
        try:
            # Check if category exists
            existing = await categories_collection.find_one({"name": category["name"]})
            if not existing:
                await categories_collection.insert_one(category)
                logger.info(f"✅ Created default category: {category['display_name']}")
        except Exception as e:
            logger.error(f"❌ Failed to create category {category['name']}: {str(e)}")

# ============================
# Helper Functions
# ============================

async def get_asset_by_id(asset_id: str, domain_id: str) -> Optional[Dict[str, Any]]:
    """Get asset by ID or asset_id"""
    collection = get_assets_collection()
    
    # Try to find by ObjectId
    if ObjectId.is_valid(asset_id):
        asset = await collection.find_one({
            "_id": ObjectId(asset_id),
            "domain_id": domain_id
        })
        if asset:
            return asset
    
    # Try by asset_id field
    asset = await collection.find_one({
        "asset_id": asset_id,
        "domain_id": domain_id
    })
    
    return asset

async def get_asset_request_by_id(request_id: str, domain_id: str) -> Optional[Dict[str, Any]]:
    """Get asset request by ID or request_id"""
    collection = get_asset_requests_collection()
    
    # Try to find by ObjectId
    if ObjectId.is_valid(request_id):
        request = await collection.find_one({
            "_id": ObjectId(request_id),
            "domain_id": domain_id
        })
        if request:
            return request
    
    # Try by request_id field
    request = await collection.find_one({
        "request_id": request_id,
        "domain_id": domain_id
    })
    
    return request

async def get_user_assets(email: str, domain_id: str) -> List[Dict[str, Any]]:
    """Get all assets assigned to a specific user"""
    collection = get_assets_collection()
    
    cursor = collection.find({
        "domain_id": domain_id,
        "assigned_to_email": email,
        "status": "Assigned"
    }).sort("assigned_at", -1)
    
    return await cursor.to_list(length=1000)

async def get_available_assets(domain_id: str, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """Get all available assets"""
    collection = get_assets_collection()
    
    filter_dict = {
        "domain_id": domain_id,
        "status": {"$in": ["Available", "Active"]}
    }
    
    if category:
        filter_dict["category"] = category
    
    cursor = collection.find(filter_dict).sort("name", 1)
    
    return await cursor.to_list(length=1000)

async def get_assets_needing_maintenance(domain_id: str, days_ahead: int = 30) -> List[Dict[str, Any]]:
    """Get assets that need maintenance in the next X days"""
    collection = get_assets_collection()
    
    today = datetime.utcnow()
    future_date = today + timedelta(days=days_ahead)
    
    # Find assets with upcoming maintenance
    cursor = collection.find({
        "domain_id": domain_id,
        "next_maintenance": {"$exists": True, "$ne": ""},
        "$expr": {
            "$and": [
                {"$gte": [{"$dateFromString": {"dateString": "$next_maintenance"}}, today]},
                {"$lte": [{"$dateFromString": {"dateString": "$next_maintenance"}}, future_date]}
            ]
        }
    }).sort("next_maintenance", 1)
    
    return await cursor.to_list(length=1000)

async def count_assets_by_status(domain_id: str) -> Dict[str, int]:
    """Count assets grouped by status"""
    collection = get_assets_collection()
    
    pipeline = [
        {"$match": {"domain_id": domain_id}},
        {"$group": {
            "_id": "$status",
            "count": {"$sum": 1}
        }}
    ]
    
    results = await collection.aggregate(pipeline).to_list(length=100)
    
    counts = {}
    for result in results:
        counts[result["_id"]] = result["count"]
    
    return counts

async def count_assets_by_category(domain_id: str) -> Dict[str, int]:
    """Count assets grouped by category"""
    collection = get_assets_collection()
    
    pipeline = [
        {"$match": {"domain_id": domain_id}},
        {"$group": {
            "_id": "$category",
            "count": {"$sum": 1}
        }}
    ]
    
    results = await collection.aggregate(pipeline).to_list(length=100)
    
    counts = {}
    for result in results:
        counts[result["_id"]] = result["count"]
    
    return counts

async def add_asset_history(asset_id: str, action: str, user: str, details: str, domain_id: str) -> bool:
    """Add a history entry to an asset"""
    collection = get_assets_collection()
    
    history_entry = {
        "action": action,
        "timestamp": datetime.utcnow(),
        "user": user,
        "details": details
    }
    
    result = await collection.update_one(
        {"_id": ObjectId(asset_id), "domain_id": domain_id},
        {
            "$push": {"history": history_entry},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    return result.modified_count > 0

async def add_request_history(request_id: str, action: str, user: str, details: str, domain_id: str) -> bool:
    """Add a history entry to an asset request"""
    collection = get_asset_requests_collection()
    
    history_entry = {
        "action": action,
        "timestamp": datetime.utcnow(),
        "user": user,
        "details": details
    }
    
    result = await collection.update_one(
        {"_id": ObjectId(request_id), "domain_id": domain_id},
        {
            "$push": {"history": history_entry},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    return result.modified_count > 0

async def search_assets(domain_id: str, query: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Search assets by various fields"""
    collection = get_assets_collection()
    
    # Create text search query
    search_filter = {
        "domain_id": domain_id,
        "$or": [
            {"asset_id": {"$regex": query, "$options": "i"}},
            {"name": {"$regex": query, "$options": "i"}},
            {"serial_number": {"$regex": query, "$options": "i"}},
            {"description": {"$regex": query, "$options": "i"}},
            {"assigned_to_name": {"$regex": query, "$options": "i"}},
            {"assigned_to_email": {"$regex": query, "$options": "i"}}
        ]
    }
    
    cursor = collection.find(search_filter).limit(limit)
    
    return await cursor.to_list(length=limit)

async def get_asset_value_summary(domain_id: str) -> Dict[str, Any]:
    """Get summary of asset values"""
    collection = get_assets_collection()
    
    pipeline = [
        {"$match": {"domain_id": domain_id}},
        {"$group": {
            "_id": None,
            "total_value": {"$sum": "$value"},
            "avg_value": {"$avg": "$value"},
            "max_value": {"$max": "$value"},
            "min_value": {"$min": "$value"},
            "count": {"$sum": 1}
        }}
    ]
    
    results = await collection.aggregate(pipeline).to_list(length=1)
    
    if results:
        return {
            "total_value": results[0].get("total_value", 0),
            "average_value": results[0].get("avg_value", 0),
            "max_value": results[0].get("max_value", 0),
            "min_value": results[0].get("min_value", 0),
            "asset_count": results[0].get("count", 0)
        }
    
    return {
        "total_value": 0,
        "average_value": 0,
        "max_value": 0,
        "min_value": 0,
        "asset_count": 0
    }

async def bulk_update_assets(asset_ids: List[str], update_data: Dict[str, Any], domain_id: str) -> int:
    """Update multiple assets at once"""
    collection = get_assets_collection()
    
    # Convert string IDs to ObjectIds
    object_ids = []
    for asset_id in asset_ids:
        if ObjectId.is_valid(asset_id):
            object_ids.append(ObjectId(asset_id))
    
    if not object_ids:
        return 0
    
    # Add updated_at timestamp
    update_data["updated_at"] = datetime.utcnow()
    
    result = await collection.update_many(
        {
            "_id": {"$in": object_ids},
            "domain_id": domain_id
        },
        {"$set": update_data}
    )
    
    return result.modified_count

# ============================
# Cleanup Functions
# ============================

async def cleanup_old_requests(days_old: int = 90) -> int:
    """Archive or delete old asset requests"""
    collection = get_asset_requests_collection()
    
    cutoff_date = datetime.utcnow() - timedelta(days=days_old)
    
    # Instead of deleting, mark as archived
    result = await collection.update_many(
        {
            "created_at": {"$lt": cutoff_date},
            "status": {"$in": ["Approved", "Rejected", "Cancelled"]}
        },
        {
            "$set": {
                "archived": True,
                "archived_at": datetime.utcnow()
            }
        }
    )
    
    return result.modified_count

async def get_database_stats() -> Dict[str, Any]:
    """Get statistics about the asset database"""
    assets_collection = get_assets_collection()
    requests_collection = get_asset_requests_collection()
    categories_collection = get_asset_categories_collection()
    
    stats = {
        "assets": await assets_collection.count_documents({}),
        "asset_requests": await requests_collection.count_documents({}),
        "categories": await categories_collection.count_documents({}),
        "collections": {
            "assets": {
                "indexes": len(await assets_collection.index_information()),
                "size": "N/A"  # Would need additional MongoDB commands
            },
            "asset_requests": {
                "indexes": len(await requests_collection.index_information()),
                "size": "N/A"
            },
            "asset_categories": {
                "indexes": len(await categories_collection.index_information()),
                "size": "N/A"
            }
        }
    }
    
    return stats

# Export all collections and utilities
__all__ = [
    'get_assets_collection',
    'get_asset_requests_collection',
    'get_asset_categories_collection',
    'get_asset_maintenance_collection',
    'initialize_asset_collections',
    'get_asset_by_id',
    'get_asset_request_by_id',
    'get_user_assets',
    'get_available_assets',
    'get_assets_needing_maintenance',
    'count_assets_by_status',
    'count_assets_by_category',
    'add_asset_history',
    'add_request_history',
    'search_assets',
    'get_asset_value_summary',
    'bulk_update_assets',
    'cleanup_old_requests',
    'get_database_stats'
]