# config/env.py
import os

def get_env_file():
    env = os.getenv("APP_ENV", "local")
# prod
    if env == "prod":
        return ".env.prod"
    elif env == "dev":
        return ".env.dev"
    else:
        return ".env.prod"
