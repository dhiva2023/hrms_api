# email_config/verify_token.py
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from envconfig.settings import get_settings

settings = get_settings()
SECRET_KEY = settings.FERNET_KEY
SALT = "email-verification"

serializer = URLSafeTimedSerializer(SECRET_KEY)

def generate_verification_token(email: str) -> str:
    return serializer.dumps(email, salt=SALT)

def verify_token(token: str, max_age: int = 1800) -> str:
    """Return email if token is valid within 30 min (1800 sec)."""
    try:
        email = serializer.loads(token, salt=SALT, max_age=max_age)
        return email
    except SignatureExpired:
        return None
    except BadSignature:
        return None
