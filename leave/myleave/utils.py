from datetime import datetime
import uuid
import jwt
from fastapi import Request, HTTPException
from pydantic import EmailStr

def calculate_leave_days(start: datetime, end: datetime) -> int:
    return (end.date() - start.date()).days + 1


def build_leave_record(email: EmailStr, data: dict):
    return {
        "id": str(uuid.uuid4()),
        "email": email,
        "leave_type": data["leave_type"],
        "start_date": convert_date_to_datetime(data["start_date"]),
        "end_date": convert_date_to_datetime(data["end_date"]),
        "days": calculate_leave_days(convert_date_to_datetime(data["start_date"]), convert_date_to_datetime(data["end_date"])),
        "status": "pending",
        "applied_date": datetime.now(),
        "reason": data.get("reason", "")
    }

def convert_date_to_datetime(d):
    return datetime.combine(d, datetime.min.time())

def calculate_leave_days(start_date, end_date):
    return (end_date - start_date).days + 1



JWT_SECRET = "supersecretkey"
ALGORITHM = "HS256"

async def auth(request: Request):
    auth_header = request.headers.get("Authorization")

    if not auth_header:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = auth_header.split(" ")[1]  # Bearer <token>

        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])

        user = {
            "email": payload.get("sub"),
            "role": payload.get("role"),
            "tenant": payload.get("tenant")
        }

        return payload, user

    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid token")