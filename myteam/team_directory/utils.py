import smtplib
import traceback
import jwt
import re
from fastapi import Header, HTTPException, status
from jose import jwt, JWTError
from envconfig.settings import get_settings
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from envconfig.settings import get_settings

settings = get_settings()
SECRET = "supersecretkey"

settings = get_settings()
SECRET_KEY = settings.JWT_SECRET
ALGORITHM = settings.JWT_ALGORITHM

async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing"
        )

    try:
        parts = authorization.split(" ")

        # Validate Bearer format properly
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="Invalid authorization format"
            )

        token = parts[1]

        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        email = payload.get("sub")
        domain_id = payload.get("domain_id")

        if not email:
            raise HTTPException(
                status_code=401,
                detail="Invalid token payload"
            )

        return {
            "email": email,
            "domain_id": domain_id
        }

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    
def send_notification(email: str, subject: str, html: str):
    sender_email = settings.SENDER_EMAIL
    sender_password = settings.SENDER_PASSWORD
    smtp_server = settings.SMTP_SERVER
    smtp_port = settings.SMTP_PORT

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
        print("❌ Email sending failed:")
        traceback.print_exc()



def create_invite_token(email: str, team_name: str, employee_id:str):
    payload = {
        "sub": email,
        "team_name": team_name,
        "employee_id": employee_id,
        "exp": datetime.utcnow() + timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET, algorithm="HS256")


async def send_team_invite_email(email: str, name: str, team_name: str, employee_id:str, inviter_name: str):
    subject = "Team Invitation!!"
    token = create_invite_token(email, team_name, employee_id)
    invite_link = f"{settings.FRONTEND_BASE_URL}/redirects/accept-invite?token={token}"

    print("invite token: ", token)

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px; background:#f9f9f9;">
        
        <h2 style="color:#1a56db;">You're Invited to Join a Team 🎉</h2>
        
        <p>Hi <strong>{name}</strong>,</p>
        
        <p><strong>{inviter_name}</strong> has invited you to join the team:</p>
        
        <div style="text-align: center; margin: 30px 0;">
            <span style="font-size: 22px; font-weight: bold; color: #1a56db; background: white; padding: 12px 20px; border-radius: 8px; display: inline-block;">
                {team_name}
            </span>
        </div>

        <p>You're now part of a collaborative workspace where you can:</p>
        <ul style="padding-left: 20px;">
            <li>Work with your team members 🤝</li>
            <li>Manage tasks and responsibilities 📋</li>
            <li>Stay aligned and productive 🚀</li>
        </ul>

        <div style="text-align: center; margin: 35px 0;">
            <a href="{invite_link}" style="background-color:#1a56db; color:white; padding:12px 24px; text-decoration:none; border-radius:6px;">
                Accept Invitation
            </a>
        </div>

        <p>If you weren’t expecting this invitation, you can safely ignore this email.</p>

        <hr style="margin: 30px 0;">
        
        <small>
            HRMS • Your Company Name • support@yourcompany.com
        </small>
    </div>
    """
    send_notification(email, subject, html)

def make_tenant_db_name(email: str) -> str:
    try:
        domain = email.split("@")[1]
    except IndexError:
        raise ValueError("Invalid email format")
   
    domain = domain.lower().strip()
    domain = re.sub(r"[^a-z0-9]", "_", domain)
    domain = re.sub(r"_+", "_", domain)
    domain = domain.strip("_")
   
    return f"tenant__{domain}"

def get_email_from_token(authorization: str) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = authorization.split(" ")[1]  # Bearer <token>
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        email = payload.get("sub")  # usually stored in 'sub'
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        return email

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")