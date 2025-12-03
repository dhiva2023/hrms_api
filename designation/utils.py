
import os
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI =  os.getenv(
    "MONGO_URI",
    "mongodb+srv://testuser:QhUWwueGVgL5xtNy@cluster0.wlpvoho.mongodb.net/"
)
DB_NAME = "test_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]


def get_designation_collection():
    """Return the global 'designation' collection."""
    return db["designation"]