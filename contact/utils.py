# utils.py
import os
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
from envconfig.settings import get_settings

settings = get_settings()

MONGO_URI = settings.MONGO_URI
DB_NAME = "test_db"

def get_contact_collection():
    """Return MongoDB collection for Contact Sales"""
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        # Test the connection
        client.admin.command("ping")
        db = client[DB_NAME]
        return db["hrms_db"]
    except ConnectionFailure as e:
        raise Exception(f"Failed to connect to MongoDB: {str(e)}")