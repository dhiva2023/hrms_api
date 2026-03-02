# config.py
import os
from dotenv import load_dotenv
from pymongo import MongoClient   # ✅ ADD

load_dotenv()

# ✅ ADD THIS (Mongo Connection)
MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise ValueError("MONGO_URI missing in .env file")

mongo_client = MongoClient(MONGO_URI)

class Config:
    SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", 465))
    SENDER_EMAIL = os.getenv("SENDER_EMAIL")
    SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")
    RECAPTCHA_SECRET_KEY = os.getenv("RECAPTCHA_SECRET_KEY")

    # ---- JWT ----
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "supersecretkey")
    JWT_SECRET = JWT_SECRET_KEY
    JWT_ALGORITHM = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 60

    FTP_HOST = os.getenv("FTP_HOST", "46.250.231.135")
    FTP_USER = os.getenv("FTP_USER", "your_ftp_username")
    FTP_PASSWORD = os.getenv("FTP_PASSWORD", "your_ftp_password")

    OTP_EXPIRY_MINUTES = int(os.getenv("OTP_EXPIRY_MINUTES", "15"))

    @classmethod
    def validate(cls):
        required = ["SENDER_EMAIL", "SENDER_PASSWORD", "JWT_SECRET_KEY"]
        missing = [key for key in required if not getattr(cls, key)]
        if missing:
            raise ValueError(f"Missing required env vars: {missing}")
