#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\hrmsapi.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

print("="*60)
print("🔍 ENVIRONMENT VARIABLES CHECK")
print(f"S3_ACCESS_KEY: {'✓ LOADED' if os.getenv('S3_ACCESS_KEY') else '✗ NOT FOUND'}")
print(f"S3_SECRET_KEY: {'✓ LOADED' if os.getenv('S3_SECRET_KEY') else '✗ NOT FOUND'}")
print(f"S3_TENANT_ID: {'✓ LOADED' if os.getenv('S3_TENANT_ID') else '✗ NOT FOUND'}")
print(f"S3_BUCKET_NAME: {os.getenv('S3_BUCKET_NAME', 'NOT FOUND')}")
print(f"S3_ENDPOINT_URL: {os.getenv('S3_ENDPOINT_URL', 'NOT FOUND')}")
# Show first few chars of keys for debugging
if os.getenv('S3_ACCESS_KEY'):
    print(f"S3_ACCESS_KEY (first 10): {os.getenv('S3_ACCESS_KEY')[:10]}...")
if os.getenv('S3_TENANT_ID'):
    print(f"S3_TENANT_ID (first 10): {os.getenv('S3_TENANT_ID')[:10]}...")
print("="*60)

from signup.cleanup import start_cleanup_scheduler   # ← NEW
from signup.routes import router as trial_router
from otp.routes import router as otp_router
from organization.routes import router as organization_router
from policy.routes import router as policy_router
from local_settings.routes import router as local_settings_router
from location.routes import router as location_router
from department.routes import router as department_router
from designation.routes import router as designation_router
from email_config.routes import router as email_config_router 
from contact.routes import router as contact_router
from tenant.routes import router as tenant_router
from selfservice.profile.routes import router as selfservice_router
from dashboard.routes import router as dashboard_router


app = FastAPI(
    title="HRMS Trial Signup API",
    description="Backend API for handling free trial signups, OTP verification, and organization management",
    version="0.1.0",
    docs_url="/hrmsapi/docs",
    redoc_url="/hrmsapi/redoc",
    openapi_url="/hrmsapi/openapi.json"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods (GET, POST, PUT, DELETE, etc.)
    allow_headers=["*"],  # Allow all headers
    expose_headers=["*"],  # Expose all headers to frontend
)

app.include_router(trial_router, prefix="/hrmsapi/trial", tags=["Trial Signup"])
app.include_router(otp_router, prefix="/hrmsapi/otp", tags=["OTP"])
app.include_router(organization_router, prefix="/hrmsapi/organization", tags=["Organization"])
app.include_router(policy_router, prefix="/hrmsapi/policy", tags=["Policy"])
app.include_router(local_settings_router, prefix="/hrmsapi/local_settings", tags=["Local Settings"])
app.include_router(location_router, prefix="/hrmsapi/location", tags=["Location"])
app.include_router(department_router, prefix="/hrmsapi/department", tags=["Department"])
app.include_router(designation_router, prefix="/hrmsapi/designation", tags=["Designation"])
app.include_router(email_config_router, prefix="/hrmsapi/email_config", tags=["Email Config"])
app.include_router(contact_router, prefix="/hrmsapi/contact", tags=["Contact"])
app.include_router(tenant_router, prefix="/hrmsapi/tenant", tags=["Tenant"])
app.include_router(selfservice_router, prefix="/hrmsapi/selfservice", tags=["Self Service"])  # NEW
app.include_router(dashboard_router, prefix="/hrmsapi/dashboard", tags=["Dashboard"])


start_cleanup_scheduler()
print("Cleanup scheduler STARTED → unverified signups will vanish after 24 hours")

@app.get("/")
def root():
    return {"message": "HRMS Trial Signup API is running!"}

@app.get("/hrmsapi/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "HRMS API", "time": "November 17, 2025"}
