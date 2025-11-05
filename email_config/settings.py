
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    MONGO_URI: str
    DB_NAME: str = "hrms_db"
    FERNET_KEY: str
    TEST_FROM_ADDRESS: str = "no-reply@example.com"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "allow"

settings = Settings()