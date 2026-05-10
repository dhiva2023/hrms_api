import os
from jose import JWTError, jwt
from fastapi import APIRouter, Depends, Query, Request
from pymongo.database import Database
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from urllib.parse import urlencode
from typing import List
from envconfig.settings import get_settings
from fastapi.encoders import jsonable_encoder
from bson import ObjectId

settings = get_settings()


router = APIRouter()
MONGO_URI = settings.MONGO_URI
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

SMTP_SERVER = settings.SMTP_SERVER
SMTP_PORT = int(settings.SMTP_PORT or 587)
EMAIL_USER = "your_email@gmail.com"
EMAIL_PASSWORD = "your_app_password"

COLLECTION_MAP = {
    "emp-fetch": "employees",
    "team-fetch": "teams",
    "dept-fetch": "departments"
}

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.JWT_ALGORITHM

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

def serialize_mongo(data):
    if isinstance(data, list):
        return [serialize_mongo(item) for item in data]

    if isinstance(data, dict):
        new_data = {}
        for key, value in data.items():
            if key == "_id":
                new_data["id"] = str(value)
            else:
                new_data[key] = serialize_mongo(value)
        return new_data
        
    if isinstance(data, ObjectId):
        return str(data)

    if isinstance(data, datetime):
        return data.isoformat()

    return data

@router.get("/search-entities")
async def search_entities(
    q: str = Query(..., min_length=1),
    fields: List[str] = Query(...),
    type: str = Query(...),  # safer than raw collection_name
    db=Depends(get_tenant_db)
):
    try:
        collection_name = COLLECTION_MAP.get(type)

        if not collection_name:
            return {
                "success": False,
                "error": "Invalid type"
            }

        query = {
            "$or": [
                {field: {"$regex": q, "$options": "i"}}
                for field in fields
            ]
        }

        collection = db[collection_name]

        cursor = collection.find(query).limit(10)
        results = await cursor.to_list(length=10)

        # for doc in results:
        #     doc["_id"] = str(doc["_id"])

        return {
            "success": True,
            "data": serialize_mongo(results)
        }
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

def send_invite_email(to_email: str, invite_data: dict, token: str):

    # 🔗 Accept link (frontend route)
    params = urlencode({
        "token": token,
        "employeeId": invite_data["employeeId"],
        "project": invite_data["projectName"]
    })

    accept_url = f"http://demohrms.ngxcorp.com/accept-invite?{params}"

    subject = f"You're invited to join {invite_data['projectName']} 🚀"

    body = f"""
    Hi,

    You have been invited to join the project: {invite_data['projectName']}

    Role: {invite_data['teamRole']}
    Start Date: {invite_data['expectedStartDate']}

    👉 Click below to accept:
    {accept_url}

    If you didn’t expect this, ignore this email.

    Regards,
    HRMS Team
    """

    msg = MIMEMultipart()
    msg["From"] = EMAIL_USER
    msg["To"] = to_email
    msg["Subject"] = subject

    msg.attach(MIMEText(body, "plain"))

    try:
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_USER, to_email, msg.as_string())
        server.quit()
    except Exception as e:
        print("Email send failed:", str(e))

def create_invite_token(data: dict):
    payload = {
        **data,
        "exp": datetime.utcnow() + timedelta(days=2)  # expiry
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)