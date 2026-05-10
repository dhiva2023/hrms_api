from fastapi import APIRouter, Depends, Header
from fastapi import Request
from jose import jwt, JWTError
from signup.utils import get_frontend_base_url
import secrets
import string
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from motor.motor_asyncio import AsyncIOMotorClient
from .utils import MONGO_URI
import smtplib
from fastapi import APIRouter, HTTPException
from datetime import datetime
from envconfig.settings import get_settings
from globalmodels import UserModel, APIResponse
from .utils import add_ids_and_active

settings = get_settings()
SECRET_KEY = "supersecretkey"
ALGORITHM = "HS256"

MONGO_URI = settings.MONGO_URI
router = APIRouter()
_mongo_client = AsyncIOMotorClient(MONGO_URI)
client = AsyncIOMotorClient(MONGO_URI)

router = APIRouter()

def generate_password(length: int = 10):
    characters = string.ascii_letters + string.digits + "!@#$%"
    password = ''.join(secrets.choice(characters) for _ in range(length))
    return password

async def get_tenant_db(request: Request):
    db = _mongo_client[request.state.tenant]
    return db

async def get_trial_db():
    db = _mongo_client["test_db"]
    return db

async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(
            status_code=401, 
            detail={
                "status":"failed",
                "message":"Authorization header missing"}
        )

    try:
        token = authorization.split(" ")[1]  # Bearer <token>
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        email = payload.get("sub")  # usually stored in 'sub'
        domain_id = payload.get("domain_id")
        if not email:
            raise HTTPException(
                status_code = 401, 
                detail = {
                   "status":'failed',
                   "message":"Invalid token payload"
                }
            )

        return {"email": email, "domain_id": domain_id}

    except JWTError:
        raise HTTPException(
            status_code=401, 
            detail={
                "status" : "failed",
                "message": "Invalid token"
            }
        )

@router.post("/invite-employee")
async def invite_employee(
    D: str,
    user: UserModel,
    db=Depends(get_tenant_db),
    current_user=Depends(get_current_user)
):
    employee_collection = db["employees"]
    trial_db = await get_trial_db()
    trail_collection = trial_db["trial_signups"]

    # 🔒 Validate email domain
    try:
        domain = user.official_email.split("@")[1]
        current_user_domain = current_user["email"].split("@")[1]

        if domain != current_user_domain:
            raise HTTPException(
                status_code=403,
                detail={
                    "status": "failed",
                    "message": "You can only invite employees within your own domain"
                }
            )
    except IndexError:
        raise HTTPException(
            status_code=400,
            detail={
                "status": "failed",
                "message": "Invalid email format"
            }
        )

    domain = domain.lower().strip()

    existing_domain = await trail_collection.find_one({"domain": domain})
    if not existing_domain:
        raise HTTPException(
            status_code=403,
            detail={
                "status": "failed",
                "message": "You can only invite employees within your own domain"
            }
        )

    # 📅 Add metadata
    user.created_at = datetime.utcnow()
    user.domain_id = D

    # 🔍 Check duplicate user
    existing_user = await employee_collection.find_one({
        "official_email": user.official_email
    })

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail={
                "status": "failed",
                "message": "User with this email already exists"
            }
        )

    # 🧠 Convert & enrich data
    user_dict = user.model_dump(exclude_none=True)

    # ✅ Add _id + is_active to all nested objects
    user_dict = add_ids_and_active(user_dict)

    # 💾 Insert into DB
    try:
        result = await employee_collection.insert_one(user_dict)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "status": "failed",
                "message": f"Database insert failed: {str(e)}"
            }
        )

    inserted_id = str(result.inserted_id)

    # 📧 Send email
    try:
        send_employee_welcome_email(
            email=user.official_email,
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
        message="Employee invited successfully",
        data=inserted_id
    )

def send_employee_welcome_email(email: str):
    """Send welcome email with employee login credentJials"""
    
    subject = "Welcome to VMASOFT – Your Employee Account Details"
    frontend_url = get_frontend_base_url()

    login_link = f"{frontend_url}/login/"

    print(f"📧 Sending employee welcome email to {email}")
    print(f"   Login page: {login_link}")

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 30px; border: 1px solid #e0e0e0; border-radius: 12px; background: #ffffff;">
        
        <h2 style="color: #1a5fb4; text-align: center;">
            Welcome to VMASOFT! 🎉
        </h2>

        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            We are delighted to welcome you to the <strong>VMASOFT team</strong>.
            Your employee account has been successfully created in our 
            <strong>HRMS (Human Resource Management System)</strong>.
        </p>

        <p style="font-size: 16px; color: #333; line-height: 1.6;">
            Below are your login credentials for accessing your official company account.
        </p>

        <div style="margin: 30px 0; padding: 20px; background: #f0f7ff; border-radius: 12px;">
            <p style="margin: 8px 0; font-size: 16px;">
                <strong>Email:</strong> {email}
            </p>
        </div>

        <div style="text-align: center; margin: 35px 0;">
            <a href="{login_link}"
               style="background: #1a5fb4; color: white; padding: 16px 40px; text-decoration: none; border-radius: 8px; font-size: 18px; font-weight: bold;">
               Login to Your Account
            </a>
        </div>

        <p style="font-size: 14px; color: #666; text-align: center;">
            Or access the login page manually:
            <br>
            <a href="{login_link}" style="color: #1a5fb4;">
                {login_link}
            </a>
        </p>

        <div style="margin-top: 25px; padding: 15px; background: #fff3cd; border-radius: 8px;">
            <p style="margin: 0; color: #856404; font-size: 14px;">
                <strong>Security Recommendation:</strong> For security purposes, we recommend changing your password after your first login.
            </p>
        </div>

        <p style="font-size: 14px; color: #333; margin-top: 25px;">
            If you face any issues logging in, please contact your HR administrator or IT support team.
        </p>

        <p style="font-size: 14px; color: #333;">
            Once again, welcome aboard! We look forward to working with you.
        </p>

        <p style="margin-top: 30px; font-size: 14px; color: #666;">
            Best Regards,<br>
            <strong>VMASOFT Team</strong>
        </p>

        <p style="font-size: 12px; color: #999; text-align: center; margin-top: 30px;">
            This is an automated message from VMASOFT HRMS. Please do not reply to this email.
        </p>

    </div>
    """
    send_notification(email, subject, html)

def send_notification(email: str, subject: str, html: str):
    sender_email = settings.SENDER_EMAIL
    sender_password = settings.SENDER_PASSWORD
    smtp_server = settings.SMTP_SERVER
    smtp_port = int(settings.SMTP_PORT or 465)

    if not sender_email or not sender_password or not smtp_server:
        # Fallback: log to console (useful in dev)
        print("⚠️ SMTP creds missing; printing verification message instead of sending email.")
        print(f"To: {email}")
        print(f"Subject: {subject}")
        print(html)
        return

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = email
    msg["Subject"] = subject
    msg.attach(MIMEText(html, "html"))

    try:
        server = smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=20)
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, email, msg.as_string())
        server.quit()
        print(f"✅ Verification email sent to {email}")
    except Exception as e:
        print(f"❌ Email sending failed: {str(e)}")