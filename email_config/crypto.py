from cryptography.fernet import Fernet
from .settings import settings

f = Fernet(settings.FERNET_KEY)

def encrypt_password(password: str) -> str:
    return f.encrypt(password.encode()).decode()

def decrypt_password(enc_password: str) -> str:
    return f.decrypt(enc_password.encode()).decode()
