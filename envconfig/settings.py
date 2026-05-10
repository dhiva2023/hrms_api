# config/settings.py
from pydantic_settings import BaseSettings
from functools import lru_cache
from .env import get_env_file

class Settings(BaseSettings):
    APP_ENV: str = "local"
    MONGO_URI: str

    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MIN_MINUTES: int = 60
    
    S3_ACCESS_KEY: str
    S3_SECRET_KEY: str
    S3_BUCKET_NAME: str
    S3_ENDPOINT_URL: str
    S3_TENANT_ID: str

    SENDER_EMAIL: str
    SENDER_PASSWORD: str
    SMTP_SERVER: str
    SMTP_PORT: int
    TEST_FROM_ADDRESS: str

    SECRET_KEY: str
    FERNET_KEY: str
    RECAPTCHA_SECRET_KEY: str

    API_BASE_URL: str
    NEXT_PUBLIC_API_BASE_URL: str

    BACKEND_BASE_URL: str
    FRONTEND_BASE_URL: str

    class Config:
        env_file = get_env_file()

@lru_cache
def get_settings():
    return Settings()