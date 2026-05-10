from itsdangerous import URLSafeTimedSerializer
from envconfig.settings import get_settings

settings = get_settings()

serializer = URLSafeTimedSerializer(settings.FERNET_KEY)

def generate_from_address_token(email: str, domain_id: str, cfg_id: str) -> str:
    payload = {"email": email, "domain_id": domain_id, "cfg_id": cfg_id}
    return serializer.dumps(payload, salt="email-from-verify")

def verify_from_address_token(token: str, max_age: int = 3600) -> dict | None:
    try:
        data = serializer.loads(token, salt="email-from-verify", max_age=max_age)
        return data  
    except:
        return None
    