#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\tenant\utils.py
import re

def make_tenant_db_name(domain: str) -> str:
    domain = domain.lower().strip()
    domain = re.sub(r"[^a-z0-9]", "_", domain)   # ngxcorp.com -> ngxcorp_com
    return f"tenant__{domain}"
