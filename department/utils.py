
import os
from motor.motor_asyncio import AsyncIOMotorClient
from envconfig.settings import get_settings
from envconfig.env import get_env_file

settings = get_settings()

MONGO_URI = settings.MONGO_URI
MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]


def get_department_collection():
    """Return the global 'department' collection."""
    return db["department"]