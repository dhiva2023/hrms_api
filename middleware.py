from fastapi import FastAPI, Request
from organization.utils import get_organization_by_subdomain

app = FastAPI()

@app.middleware("http")
async def subdomain_middleware(request: Request, call_next):
    host = request.headers.get("host", "")
    parts = host.split(".")
    # Example: tcs.yenerp.com → "tcs"
    subdomain = parts[0] if len(parts) > 2 else None
    request.state.subdomain = subdomain


    if subdomain:
        org = await get_organization_by_subdomain(subdomain)
        request.state.domain_id = org["domain_id"] if org else None

    response = await call_next(request)
    return response
