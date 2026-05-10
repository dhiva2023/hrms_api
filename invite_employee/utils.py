import os
from motor.motor_asyncio import AsyncIOMotorClient
from envconfig.settings import get_settings
from typing import Any
from bson import ObjectId
from typing import Any

settings = get_settings()
MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]


def get_email_config_collection():
    """Return the global 'email_config' collection."""
    return db["test_users"]


def add_ids_and_active(data: Any, in_list: bool = False, is_root: bool = True):
    if isinstance(data, list):
        return [add_ids_and_active(item, in_list=True, is_root=False) for item in data]

    elif isinstance(data, dict):
        # 🚫 Skip empty dicts
        if not data:
            return data

        # ✅ Add _id only for root or list items
        if (is_root or in_list) and "_id" not in data:
            data["_id"] = ObjectId()

        # ✅ Add is_active only for meaningful objects
        if data.get("is_active") is not True:
            data["is_active"] = True

        for key, value in data.items():
            data[key] = add_ids_and_active(value, in_list=False, is_root=False)

    return data