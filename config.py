# config.py
from pymongo import MongoClient
from envconfig.settings import get_settings

settings = get_settings()

# ✅ ADD THIS (Mongo Connection)
MONGO_URI = settings.MONGO_URI
if not MONGO_URI:
    raise ValueError("MONGO_URI missing in .env file")

mongo_client = MongoClient(MONGO_URI)

class Config:
    SMTP_SERVER = settings.SMTP_SERVER
    SMTP_PORT = int(settings.SMTP_PORT)
    SENDER_EMAIL = settings.SENDER_EMAIL
    SENDER_PASSWORD = settings.SENDER_PASSWORD
    RECAPTCHA_SECRET_KEY = settings.RECAPTCHA_SECRET_KEY

    # ---- JWT ----
    JWT_SECRET_KEY = settings.JWT_SECRET
    JWT_ALGORITHM = settings.JWT_ALGORITHM
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 60

    FTP_HOST = "46.250.231.135"
    FTP_USER = "FTP_USER", "your_ftp_username"
    FTP_PASSWORD = "FTP_PASSWORD", "your_ftp_password"

    OTP_EXPIRY_MINUTES =  15

    @classmethod
    def validate(cls):
        required = ["SENDER_EMAIL", "SENDER_PASSWORD", "JWT_SECRET_KEY"]
        missing = [key for key in required if not getattr(cls, key)]
        if missing:
            raise ValueError(f"Missing required env vars: {missing}")