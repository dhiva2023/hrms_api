import jwt
from fastapi_mail import ConnectionConfig
from fastapi import APIRouter, Depends, Request, HTTPException, Query
from fastapi import Request
from signup.utils import get_frontend_base_url
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timedelta
from envconfig.settings import get_settings
from .models import TeamCreateSchema
from .utils import get_current_user, get_email_from_token
from globalmodels import APIResponse
import logging
from config import Config
from .utils import send_team_invite_email, make_tenant_db_name
from fastapi import Header, HTTPException

settings = get_settings()
SECRET_KEY = "supersecretkey"
ALGORITHM = "HS256"

MONGO_URI = settings.MONGO_URI
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

logger = logging.getLogger(__name__)

conf = ConnectionConfig(
    MAIL_USERNAME=Config.SENDER_EMAIL,
    MAIL_PASSWORD=Config.SENDER_PASSWORD,
    MAIL_FROM=Config.SENDER_EMAIL or "no-reply@hrms.com",
    MAIL_PORT=465,
    MAIL_SERVER="smtp.gmail.com",          
    MAIL_STARTTLS=False,
    MAIL_SSL_TLS=True,

    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
)

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

@router.post("/invite-member")
async def create_team_entry(
    payload: TeamCreateSchema,
    db=Depends(get_tenant_db),
    current_user=Depends(get_current_user)
):
    teams_collection = db["teams"]
    now = datetime.utcnow()
    data = payload.dict()

    try:
        requesting_emp = await db["employees"].find_one({
            "official_email": current_user["email"],
            "is_active": True
        })

    except Exception:
        raise HTTPException(
            status_code=500,
            detail={
                "status": "failed",
                "message": "Unable to fetch the team requesting user!!"
            }
        )
    
    base_team_name = f"{requesting_emp["employee_id"]}_team"
    team_name = base_team_name

    is_team_exists = await db["teams"].find_one({
        "team_name": team_name,
        "is_active": True
    })

    # if is_team_exists:
    #     raise HTTPException(status_code=400, detail="team already exists!!")
    if is_team_exists:
        # existing members in DB
        existing_members = {
            member["employee_id"] for member in is_team_exists.get("members", [])
        }

        # incoming members from payload
        # incoming_members = {
        #     member["employee_id"] for member in data.get("members", [])
        # }

        incoming_members = data.get("members", [])
        incoming_member_ids = {
            member["employee_id"] for member in incoming_members
        }

        # find duplicates
        # duplicate_members = existing_members.intersection(incoming_members)
        duplicate_members = existing_members.intersection(incoming_member_ids)

        if duplicate_members:
            raise HTTPException(
                status_code=400,
                detail=f"Members already exist in team: {list(duplicate_members)}"
        )
        try:
            result = await db["teams"].update_one(
                {
                    "team_name": team_name,
                    "is_active": True
                },
                {
                    "$addToSet": {
                        "members": {
                            "$each": incoming_members
                        }
                    },
                    "$set": {
                        "updated_at": datetime.utcnow()
                    }
                }
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

        APIResponse(
            success=True,
            data='',
            message="New members added to existing team (duplicates ignored)"
        )
    
    if not is_team_exists:
        team_doc = {
            "team_role": data.get("teamRole"),
            "reason": data.get("reason"),
            "expectedStartDate": data.get("expectedStartDate"),
            "durationType": data.get("durationType"),
            "endDate": data.get("endDate"),
            "project_name": data.get("projectName"),
            "priority": data.get("priority"),
            "members": data.get("members"),
            "team_name": team_name,
            "review":"pending",
            "created_at": now,
            "updated_at": now,
            "is_active": True,
            "created_by": current_user["email"],
            "domain_id": current_user["domain_id"],
        }

        result = await teams_collection.insert_one(team_doc)

        member_ids = [m["employee_id"] for m in data.get("members", [])]

        employees = await db["employees"].find(
            {"employee_id": {"$in": member_ids}}
        ).to_list(length=len(member_ids))

        for emp in employees:
            email = emp.get("official_email")
            name = emp.get("first_name")
            employee_id = emp.get("employee_id")

            if not email:
                continue
            try:
                await send_team_invite_email(
                    email=email,
                    name=name,
                    team_name=team_name,
                    employee_id=employee_id,
                    inviter_name=f"{requesting_emp["first_name"] + ' ' + requesting_emp["last_name"]}"
                )
            except Exception:
                raise HTTPException(
                    status_code=500,
                    detail={
                        "status": "failed",
                        "message": "User created but email sending failed"
                    }
                )

    return APIResponse(
        success=True,
        message="Team entry created successfully",
    )


@router.post("/accept-invite")
async def accept_invite(data: dict):
    token = data.get("token")

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        email = payload.get("sub")
        team_name = payload.get("team_name")
        employee_id = payload.get("employee_id")
        tenant_db = make_tenant_db_name(email)
        db = _mongo_client[tenant_db]

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=400, detail="Invite expired")
    
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=400, detail="Invalid token")
    
    await db["employees"].update_one(
        {"official_email": email},
        {"$addToSet": {"teams": team_name}}
    )

    await db["teams"].update_one(
        {
            "team_name": team_name,
            "members.employee_id": employee_id
        },
        {
            "$set": {
                "members.$.status": "accepted"
            }
        }
    )

    return {"message": "Joined team successfully"}


@router.get('/fetch-team')
async def fetch_team(db=Depends(get_tenant_db), authorization: str = Header(None)):
    team_collection = db['teams']
    email = get_email_from_token(authorization)

    cursor = team_collection.find({"created_by": email})
    records = []
    
    async for doc in cursor:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        records.append(doc)

    return APIResponse(
        success=True,
        data=records,
        message="Team fetched successfully!"
    )


@router.get("/attendance")
async def fetch_team_attendance(
    date: str = Query(...),
    current_user: dict = Depends(get_current_user),
    db = Depends(get_tenant_db)
):
    try:
        requested_date = datetime.strptime(date, "%Y-%m-%d").date()
        today = datetime.now().date()

        if requested_date > today:
            raise HTTPException(
                status_code=200,
                detail="Future dates are not allowed"
            )
        
        user_email = current_user.get("email")

        # ── 1. Get Team ─────────────────────────────
        team = await db["teams"].find_one({
            "created_by": user_email,
            "is_active": True
        })

        if not team:
            raise HTTPException(status_code=404, detail="Team not found")

        member_ids = [m["employee_id"] for m in team.get("members", [])]

        if not member_ids:
            return []

        # ── 2. Get Employees (to map email) ─────────
        employees = await db["employees"].find(
            {"employee_id": {"$in": member_ids}}
        ).to_list(length=len(member_ids))

        # Create employee lookup
        emp_map = {emp["employee_id"]: emp for emp in employees}
        emails = [emp["official_email"] for emp in employees]

        # ── 3. Date Range (IMPORTANT) ───────────────
        start_date = datetime.fromisoformat(date)
        end_date = start_date + timedelta(days=1)

        # ── 4. Fetch Attendance ─────────────────────
        try:
            attendance_records = await db["attendance"].find({
                "email": {"$in": emails},
                "date": {
                    "$gte": start_date,
                    "$lt": end_date
                }
            }).to_list(length=len(emails))

            # if(len(attendance_records) == 0):
            #     return APIResponse(
            #         success=True,
            #         data=attendance_records,
            #         message="Attendance Records for the given date is empty"
            #     )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        
        # Map attendance by email
        att_map = {att["email"]: att for att in attendance_records}

        # ── 5. Merge Data ───────────────────────────
        response = []

        for emp_id in member_ids:
            emp = emp_map.get(emp_id)

            if not emp:
                continue

            att = att_map.get(emp["official_email"])

            response.append({
                "id":str(emp["_id"]),
                "employee_id": emp["employee_id"],
                "name": f"{emp.get('first_name', '')} {emp.get('last_name', '')}".strip(),
                "email": emp.get("official_email"),
                "department": emp.get("department", {}).get("name"),
                "status": att.get("status") if att else "absent",
                "check_in": att.get("check_in") if att else None,
                "check_out": att.get("check_out") if att else None,
                "sessions": att.get("sessions") if att else None,
                "total_hours": att.get("total_hours", 0) if att else 0,
                "is_punched_in": att.get("is_punched_in", False) if att else False,
            })

        return APIResponse(
            success=True,
            data=response,
            message="Team attendance fetched successfully!!"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))