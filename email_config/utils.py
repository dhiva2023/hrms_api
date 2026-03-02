import os
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb+srv://admin:3Kdp4Vb85XUqKB4w@cluster0.wlpvoho.mongodb.net/"
)
DB_NAME = "test_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]


def get_email_config_collection():
    """Return the global 'email_config' collection."""
    return db["email_config"]