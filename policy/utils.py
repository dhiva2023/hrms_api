# organization/utils.py
import os
from motor.motor_asyncio import AsyncIOMotorClient
from envconfig.settings import get_settings

settings = get_settings()

MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]

def get_policy_collection():
    """Return the global 'policy' collection."""
    return db["policy"]