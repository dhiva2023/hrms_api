import re
import jwt
from starlette.middleware.base import BaseHTTPMiddleware
from envconfig.settings import get_settings
 
settings = get_settings()
JWT_SECRET = settings.JWT_SECRET
ALGORITHM = settings.JWT_ALGORITHM
 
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
 
def decode_token(token: str):
    return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
 
class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        tenant_email = None
        auth_header = request.headers.get("Authorization")
 
        if auth_header and auth_header.startswith("Bearer "):
            try:
                token = auth_header.split(" ")[1]
                payload = decode_token(token)
                tenant_email = payload.get("sub")
 
            except Exception:
                pass
 
        if tenant_email:
            tenant_db = make_tenant_db_name(tenant_email)
            request.state.tenant = tenant_db
 
        response = await call_next(request)
        return response