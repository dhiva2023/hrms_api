# utils.py
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
from dotenv import load_dotenv
import os

load_dotenv()

MONGO_URI =  os.getenv(
    "MONGO_URI",
    "mongodb://admin:YenE580nOOUE6cDhQERP@194.233.78.90:27017/admin"
    "?appName=mongosh+2.1.1&authSource=admin&authMechanism=SCRAM-SHA-256"
    "&replicaSet=yenerp-cluster"
)
DB_NAME = os.getenv("DB_NAME", "hrms_db")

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
    