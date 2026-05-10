from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from envconfig.settings import get_settings

settings = get_settings()

print("="*60)
print("ENVIRONMENT VARIABLES CHECK")
print(f"S3_ACCESS_KEY: {'OK' if settings.S3_ACCESS_KEY else 'NOT FOUND'}")
print(f"S3_SECRET_KEY: {'OK' if settings.S3_SECRET_KEY else 'NOT FOUND'}")
print(f"S3_TENANT_ID:  {'OK' if settings.S3_TENANT_ID else 'NOT FOUND'}")
print(f"S3_BUCKET_NAME: {settings.S3_BUCKET_NAME}")
print(f"S3_ENDPOINT_URL: {settings.S3_ENDPOINT_URL}")
print("="*60)

from envconfig.settings import get_settings
from envconfig.env import get_env_file
from signup.cleanup import start_cleanup_scheduler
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
from selfservice.profile.routes import router as profile_router
from selfservice.dailyattendance.routes import router as dailyattendance_router
from dashboard.routes import router as dashboard_router
from invite_employee.routes import router as invite_employee_router
from selfservice.forms.routes import router as forms_router
from adminconsole.roles.routes import router as roles_router
from middleware.tenant_middleware import TenantMiddleware
from leave.myleave.routes import router as myleave_router
from leave.leave_policy.routes import router as leave_policy_router
from common.search import router as search_router
from leave.leave_entry.routes import router as leave_entry_router
from leave.leave_calendar.routes import router as leave_calendar_router
from payroll.routes import router as payroll_router
from attendance.shiftmanagement.routes import router as shift_router
from attendance.shift_schedule.router import router as shift_schedule_router
from attendance.myattendance.routes import router as myattendance_router
from myteam.router import router as myteam_router

app = FastAPI(
    title="HRMS Trial Signup API",
    description="Backend API for HRMS",
    version="0.1.0",
    docs_url="/hrmsapi/docs",
    redoc_url="/hrmsapi/redoc",
    openapi_url="/hrmsapi/openapi.json"
)

app.add_middleware(
 TenantMiddleware
)

ALLOWED_ORIGINS = [
    settings.FRONTEND_BASE_URL
]

ALLOWED_ORIGINS = list(set(ALLOWED_ORIGINS))

env_file = get_env_file()
print("*************************************")
print("Environment :", settings.APP_ENV)
print("API_BASE_URL:", settings.API_BASE_URL)
print("BACKEND_BASE_URL:", settings.BACKEND_BASE_URL)
print("FRONTEND_BASE_URL:", settings.FRONTEND_BASE_URL)
print("NEXT_PUBLIC_API_BASE_URL: ", settings.NEXT_PUBLIC_API_BASE_URL)
print("Using env file:", get_env_file())
print("*************************************")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(trial_router,           prefix="/hrmsapi/trial",                        tags=["Trial Signup"])
app.include_router(otp_router,             prefix="/hrmsapi/otp",                          tags=["OTP"])
app.include_router(organization_router,    prefix="/hrmsapi/organization",                 tags=["Organization"])
app.include_router(policy_router,          prefix="/hrmsapi/policy",                       tags=["Policy"])
app.include_router(local_settings_router,  prefix="/hrmsapi/local_settings",               tags=["Local Settings"])
app.include_router(location_router,        prefix="/hrmsapi/location",                     tags=["Location"])
app.include_router(department_router,      prefix="/hrmsapi/department",                   tags=["Department"])
app.include_router(designation_router,     prefix="/hrmsapi/designation",                  tags=["Designation"])
app.include_router(email_config_router,    prefix="/hrmsapi/email_config",                 tags=["Email Config"])
app.include_router(contact_router,         prefix="/hrmsapi/contact",                      tags=["Contact"])
app.include_router(tenant_router,          prefix="/hrmsapi/tenant",                       tags=["Tenant"])
app.include_router(profile_router,         prefix="/hrmsapi/selfservice/profile",          tags=["Profile"])
app.include_router(dailyattendance_router, prefix="/hrmsapi/selfservice/dailyattendance",  tags=["Daily Attendance"])
app.include_router(dashboard_router,       prefix="/hrmsapi/dashboard",                    tags=["Dashboard"])
app.include_router(invite_employee_router, prefix="/hrmsapi",                              tags=["Invite Employee"])
app.include_router(forms_router,           prefix="/hrmsapi/selfservice/forms",            tags=["Forms"])
app.include_router(roles_router,           prefix="/hrmsapi/adminconsole/roles",           tags=["Admin Console - Roles"])
app.include_router(myleave_router,         prefix="/hrmsapi/leave",                        tags=["My Leave"])
app.include_router(leave_policy_router,    prefix="/hrmsapi/leave/types",                  tags=["Leave Policy"])
app.include_router(search_router,          prefix="/hrmsapi",                              tags=["Search"])
app.include_router(leave_entry_router,     prefix="/hrmsapi/leave/entry",                  tags=["Leave Entry"])
app.include_router(leave_calendar_router,  prefix="/hrmsapi/leave/calendar",               tags=["Leave Calendar"])
app.include_router(payroll_router,         prefix="/hrmsapi/payroll",                      tags=["Payroll"])
app.include_router(shift_router,           prefix="/hrmsapi/shift",                        tags=["Shift Management"])
app.include_router(shift_schedule_router,  prefix="/hrmsapi/attendance/shift-schedule",    tags=["Shift Schedule"])
app.include_router(myattendance_router,    prefix="/hrmsapi/attendance/myattendance",      tags=["My Attendance"])
app.include_router(myteam_router,          prefix="/hrmsapi/my-team",                       tags=["My Team"])

start_cleanup_scheduler()
print("Cleanup scheduler STARTED")

@app.get("/hrmsapi/debug/connections", tags=["Debug"])
async def debug_connections():
    from motor.motor_asyncio import AsyncIOMotorClient
    client = AsyncIOMotorClient("mongodb+srv://admin:3Kdp4Vb85XUqKB4w@cluster0.wlpvoho.mongodb.net/")
    db = client["hrrs"]
    

    cursor = db.connections.find({}).limit(3)
    docs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        docs.append(doc)
    
    return {
        "count": len(docs),
        "sample_docs": docs,
        "note": "db_name field எந்த key-ல் இருக்குன்னு இதை பாருங்கள்"
    }

@app.get("/")
def root():
    return {
        "env": settings.APP_ENV,
        # "db": settings.DATABASE_URL,
        "base_url": settings.BACKEND_BASE_URL,
        "message": "HRMS API is running!",
    }

@app.get("/hrmsapi/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "HRMS API"}