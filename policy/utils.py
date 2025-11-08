# organization/utils.py
import os
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://admin:YenE580nOOUE6cDhQERP@194.233.78.90:27017/admin"
    "?appName=mongosh+2.1.1&authSource=admin&authMechanism=SCRAM-SHA-256"
    "&replicaSet=yenerp-cluster"
)
DB_NAME = "hrms_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]

def get_policy_collection():
    """Return the global 'policy' collection."""
    return db["policy"]