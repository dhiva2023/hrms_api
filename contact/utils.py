# utils.py
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
from dotenv import load_dotenv
import os

load_dotenv()

MONGO_URI =  os.getenv(
    "MONGO_URI",
    "mongodb+srv://testuser:QhUWwueGVgL5xtNy@cluster0.wlpvoho.mongodb.net/"
)
DB_NAME = os.getenv("DB_NAME", "test_db")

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
    