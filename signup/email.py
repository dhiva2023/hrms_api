# C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\signup\email.py
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig
from config import Config
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

conf = ConnectionConfig(
    MAIL_USERNAME=Config.SENDER_EMAIL,
    MAIL_PASSWORD=Config.SENDER_PASSWORD,
    MAIL_FROM=Config.SENDER_EMAIL or "no-reply@hrms.com",
    MAIL_PORT=465,
    MAIL_SERVER="smtp.gmail.com",          
    MAIL_TLS=False,
    MAIL_SSL=True,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
)

async def send_verification_email(email: str, name: str, code: str):
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px; background:#f9f9f9;">
        <h2 style="color:#1a56db;">Welcome to HRMS, {name}!</h2>
        <p>Your 15-day trial has been created successfully!</p>
        <p>Please verify your email address with this code:</p>
        <div style="text-align: center; margin: 40px 0;">
            <span style="font-size: 48px; font-weight: bold; letter-spacing: 15px; color: #1a56db; background: white; padding: 15px; border-radius: 10px; display: inline-block;">
                {code[0]} {code[1]} {code[2]} {code[3]} {code[4]} {code[5]}
            </span>
        </div>
        <p><strong>This code expires in 15 minutes.</strong></p>
        <p>If you didn't sign up, you can safely ignore this email.</p>
        <hr>
        <small>HRMS • Your Company Name • support@yourcompany.com</small>
    </div>
    """

    message = MessageSchema(
        subject="Your HRMS Verification Code",
        recipients=[email],
        body=html,
        subtype="html"
    )

    fm = FastMail(conf)
    try:
        await fm.send_message(message)
        logger.info(f"Verification email sent to {email}")
    except Exception as e:
        logger.error(f"Failed to send email to {email}: {str(e)}")
        raise  # Remove this line in production if you don't want signup to fail