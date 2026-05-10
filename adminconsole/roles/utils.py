
#C:\Users\PC User\Downloads\HRMS-Backend-final\HRMS-API-main\adminconsole\roles\utils.py
"""
utils.py — Helpers for Roles & Permissions module
(JWT auth, slug generator, color picker, permission seed data)
"""

import re
import random
from datetime import datetime
from typing import Optional

from fastapi import HTTPException, Header
from jose import JWTError, jwt

from routes import get_roles_collection, get_permissions_collection
from envconfig.settings import get_settings

settings = get_settings()
# ─────────────────────────────────────────────
# JWT Config  (match your existing auth setup)
# ─────────────────────────────────────────────
SECRET_KEY = settings.JWT_SECRET          # replace with os.getenv("SECRET_KEY")
ALGORITHM  = settings.JWT_ALGORITHM


async def get_current_user(authorization: str = Header(...)) -> dict:
    """
    FastAPI dependency — validates Bearer token.
    Usage: current_user: dict = Depends(get_current_user)
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    token = authorization.split(" ", 1)[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload                          # { user_id, email, domain_id, ... }
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


async def require_admin(current_user: dict) -> dict:
    """
    Checks that the user's role includes 'admin.manage.roles' permission.
    Call after get_current_user.
    """
    role_id = current_user.get("role_id")
    if not role_id:
        raise HTTPException(status_code=403, detail="No role assigned")

    collection = get_roles_collection()
    role = await collection.find_one({"id": role_id})
    if not role:
        raise HTTPException(status_code=403, detail="Role not found")

    if "admin.manage.roles" not in role.get("permission_codes", []):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    return current_user


# ─────────────────────────────────────────────
# Slug & Color helpers
# ─────────────────────────────────────────────

def slugify(text: str) -> str:
    """'HR Manager' → 'hr-manager'"""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    return re.sub(r"-+", "-", text)


async def unique_slug(name: str) -> str:
    """Returns a slug that doesn't collide with existing role IDs in MongoDB."""
    collection = get_roles_collection()
    base = slugify(name)
    candidate = base
    counter = 1
    while await collection.find_one({"id": candidate}):
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


def random_color() -> str:
    """Returns a random hex color, e.g. '#3a7fb5'."""
    return "#{:06x}".format(random.randint(0, 0xFFFFFF))


# ─────────────────────────────────────────────
# Role document builder
# ─────────────────────────────────────────────

async def build_role_doc(
    role_id: str,
    name: str,
    description: str,
    is_default: bool,
    color: str,
    permission_ids: list,
) -> dict:
    """
    Assembles the MongoDB document for a role.
    Also denormalizes permission codes for fast permission-check queries.
    """
    perm_collection = get_permissions_collection()
    codes = []
    if permission_ids:
        cursor = perm_collection.find({"id": {"$in": permission_ids}})
        perms  = await cursor.to_list(length=1000)
        codes  = [p["code"] for p in perms]

    now = datetime.utcnow().isoformat()
    return {
        "id":               role_id,
        "name":             name,
        "description":      description,
        "is_default":       is_default,
        "color":            color,
        "permissions":      permission_ids,    # list of IDs  → for frontend
        "permission_codes": codes,             # list of codes → for fast auth checks
        "user_count":       0,
        "created_at":       now,
        "updated_at":       now,
    }


# ─────────────────────────────────────────────
# Document → Response dict  (camelCase for frontend)
# ─────────────────────────────────────────────

def format_role(doc: dict) -> dict:
    return {
        "id":          doc["id"],
        "name":        doc["name"],
        "description": doc.get("description", ""),
        "userCount":   doc.get("user_count", 0),
        "isDefault":   doc.get("is_default", False),
        "permissions": doc.get("permissions", []),
        "color":       doc.get("color", "#3b82f6"),
        "createdAt":   doc.get("created_at"),
        "updatedAt":   doc.get("updated_at"),
    }


def format_permission(doc: dict) -> dict:
    return {
        "id":          doc["id"],
        "name":        doc["name"],
        "description": doc.get("description", ""),
        "category":    doc["category"],
        "code":        doc["code"],
        "moduleId":    doc["module_id"],       # snake → camel for frontend
    }


# ─────────────────────────────────────────────
# Permission seed data  (all 63 from frontend)
# ─────────────────────────────────────────────

PERMISSION_SEED_DATA = [
    # ── Self Service ──
    {"id": "ss_view_profile",          "name": "View Profile",          "description": "View own profile",             "category": "basic",   "code": "selfservice.view.profile",       "module_id": "selfservice"},
    {"id": "ss_edit_profile",          "name": "Edit Profile",          "description": "Edit own profile info",        "category": "basic",   "code": "selfservice.edit.profile",       "module_id": "selfservice"},
    {"id": "ss_view_payroll",          "name": "View Payslips",         "description": "Access own payslips",          "category": "basic",   "code": "selfservice.view.payroll",       "module_id": "selfservice"},
    {"id": "ss_view_assets",           "name": "View Assets",           "description": "View assigned assets",         "category": "basic",   "code": "selfservice.view.assets",        "module_id": "selfservice"},
    {"id": "ss_manage_tasks",          "name": "Manage Tasks",          "description": "Create and manage tasks",      "category": "basic",   "code": "selfservice.manage.tasks",       "module_id": "selfservice"},
    {"id": "ss_submit_resignation",    "name": "Submit Resignation",    "description": "Submit resignation request",   "category": "basic",   "code": "selfservice.submit.resignation", "module_id": "selfservice"},
    {"id": "ss_access_letters",        "name": "Access Letters",        "description": "View HR letters",              "category": "basic",   "code": "selfservice.access.letters",     "module_id": "selfservice"},
    {"id": "ss_submit_forms",          "name": "Submit Forms",          "description": "Submit HR forms",              "category": "basic",   "code": "selfservice.submit.forms",       "module_id": "selfservice"},
    # ── My Team ──
    {"id": "team_view_dashboard",      "name": "Team Dashboard",        "description": "View team dashboard",          "category": "team",    "code": "myteam.view.dashboard",          "module_id": "myteam"},
    {"id": "team_view_directory",      "name": "Team Directory",        "description": "Browse team directory",        "category": "team",    "code": "myteam.view.directory",          "module_id": "myteam"},
    {"id": "team_manage_approvals",    "name": "Manage Approvals",      "description": "Approve team requests",        "category": "team",    "code": "myteam.manage.approvals",        "module_id": "myteam"},
    {"id": "team_view_reports",        "name": "View Reports",          "description": "Access team reports",          "category": "reports", "code": "myteam.view.reports",            "module_id": "myteam"},
    {"id": "team_view_orgchart",       "name": "View Org Chart",        "description": "See org hierarchy",            "category": "basic",   "code": "myteam.view.orgchart",           "module_id": "myteam"},
    # ── Attendance ──
    {"id": "att_view_self",            "name": "My Attendance",         "description": "View own attendance logs",     "category": "basic",   "code": "attendance.view.self",           "module_id": "attendance"},
    {"id": "att_mark",                 "name": "Mark Attendance",       "description": "Mark own attendance",          "category": "basic",   "code": "attendance.mark",                "module_id": "attendance"},
    {"id": "att_regularize",           "name": "Regularization",        "description": "Request regularization",       "category": "basic",   "code": "attendance.regularize",          "module_id": "attendance"},
    {"id": "att_view_team",            "name": "Team Attendance",       "description": "View team attendance",         "category": "team",    "code": "attendance.view.team",           "module_id": "attendance"},
    {"id": "att_approve_team",         "name": "Approve Team",          "description": "Approve team corrections",     "category": "team",    "code": "attendance.approve.team",        "module_id": "attendance"},
    {"id": "att_manage_shifts",        "name": "Manage Shifts",         "description": "Configure shifts & schedules", "category": "admin",   "code": "attendance.manage.shifts",       "module_id": "attendance"},
    {"id": "att_view_all",             "name": "View All Attendance",   "description": "View org-wide attendance",     "category": "admin",   "code": "attendance.view.all",            "module_id": "attendance"},
    {"id": "att_reports",              "name": "Attendance Reports",    "description": "Access attendance analytics",  "category": "reports", "code": "attendance.reports",             "module_id": "attendance"},
    # ── Leave ──
    {"id": "leave_apply",              "name": "Apply Leave",           "description": "Submit leave applications",    "category": "basic",   "code": "leave.apply",                    "module_id": "leave"},
    {"id": "leave_view_self",          "name": "View My Leave",         "description": "Check own leave balance",      "category": "basic",   "code": "leave.view.self",                "module_id": "leave"},
    {"id": "leave_view_calendar",      "name": "Leave Calendar",        "description": "View leave calendar",          "category": "basic",   "code": "leave.view.calendar",            "module_id": "leave"},
    {"id": "leave_view_team",          "name": "View Team Leave",       "description": "View team leave status",       "category": "team",    "code": "leave.view.team",                "module_id": "leave"},
    {"id": "leave_approve_team",       "name": "Approve Team Leave",    "description": "Approve team leave requests",  "category": "team",    "code": "leave.approve.team",             "module_id": "leave"},
    {"id": "leave_manage_policy",      "name": "Manage Policies",       "description": "Configure leave policies",     "category": "admin",   "code": "leave.manage.policy",            "module_id": "leave"},
    {"id": "leave_entry",              "name": "Leave Entry",           "description": "Admin leave entry/override",   "category": "admin",   "code": "leave.entry",                    "module_id": "leave"},
    {"id": "leave_approve_all",        "name": "Approve All Leave",     "description": "Approve all leave requests",   "category": "admin",   "code": "leave.approve.all",              "module_id": "leave"},
    # ── Payroll ──
    {"id": "pay_view_payslip",         "name": "View Payslips",         "description": "View own payslips",            "category": "basic",   "code": "payroll.view.payslip",           "module_id": "payroll"},
    {"id": "pay_view_team",            "name": "View Team Payroll",     "description": "View team payroll data",       "category": "team",    "code": "payroll.view.team",              "module_id": "payroll"},
    {"id": "pay_view_salary_structure","name": "Salary Structure",      "description": "View salary structure config", "category": "admin",   "code": "payroll.view.salary",            "module_id": "payroll"},
    {"id": "pay_edit_salary",          "name": "Edit Salary",           "description": "Modify salary components",     "category": "admin",   "code": "payroll.edit.salary",            "module_id": "payroll"},
    {"id": "pay_process",              "name": "Process Payroll",       "description": "Run payroll processing",       "category": "admin",   "code": "payroll.process",                "module_id": "payroll"},
    {"id": "pay_approve",              "name": "Approve Payroll",       "description": "Approve payroll runs",         "category": "admin",   "code": "payroll.approve",                "module_id": "payroll"},
    {"id": "pay_reimbursement",        "name": "Reimbursements",        "description": "Manage reimbursement claims",  "category": "team",    "code": "payroll.reimbursement",          "module_id": "payroll"},
    {"id": "pay_reports",              "name": "Payroll Reports",       "description": "Access payroll analytics",     "category": "reports", "code": "payroll.reports",                "module_id": "payroll"},
    # ── Performance ──
    {"id": "perf_self_appraisal",      "name": "Self Appraisal",        "description": "Complete self-assessment",     "category": "basic",   "code": "performance.self.appraisal",     "module_id": "performance"},
    {"id": "perf_set_goals",           "name": "Set Goals",             "description": "Set and track own goals",      "category": "basic",   "code": "performance.set.goals",          "module_id": "performance"},
    {"id": "perf_view_team",           "name": "View Team Perf",        "description": "View team performance",        "category": "team",    "code": "performance.view.team",          "module_id": "performance"},
    {"id": "perf_review_team",         "name": "Review Team",           "description": "Conduct team appraisals",      "category": "team",    "code": "performance.review.team",        "module_id": "performance"},
    {"id": "perf_give_feedback",       "name": "Give Feedback",         "description": "Provide performance feedback", "category": "team",    "code": "performance.give.feedback",      "module_id": "performance"},
    {"id": "perf_review_all",          "name": "Review All",            "description": "Review all appraisals",        "category": "admin",   "code": "performance.review.all",         "module_id": "performance"},
    {"id": "perf_configure",           "name": "Configure Cycles",      "description": "Configure review cycles",      "category": "admin",   "code": "performance.configure",          "module_id": "performance"},
    # ── Learning ──
    {"id": "learn_enroll",             "name": "Enroll in Courses",     "description": "Self-enroll in courses",       "category": "basic",   "code": "learning.enroll",                "module_id": "learning"},
    {"id": "learn_view_progress",      "name": "View Progress",         "description": "Track own learning",           "category": "basic",   "code": "learning.view.progress",         "module_id": "learning"},
    {"id": "learn_view_catalog",       "name": "Course Catalog",        "description": "Browse course catalog",        "category": "basic",   "code": "learning.view.catalog",          "module_id": "learning"},
    {"id": "learn_view_certifications","name": "View Certifications",   "description": "View own certs",               "category": "basic",   "code": "learning.view.certifications",   "module_id": "learning"},
    {"id": "learn_assign_team",        "name": "Assign to Team",        "description": "Assign training to team",      "category": "team",    "code": "learning.assign.team",           "module_id": "learning"},
    {"id": "learn_view_team",          "name": "View Team Learning",    "description": "Monitor team progress",        "category": "team",    "code": "learning.view.team",             "module_id": "learning"},
    {"id": "learn_assign_all",         "name": "Assign to All",         "description": "Assign org-wide training",     "category": "admin",   "code": "learning.assign.all",            "module_id": "learning"},
    {"id": "learn_configure",          "name": "Configure LMS",         "description": "Configure learning system",    "category": "admin",   "code": "learning.configure",             "module_id": "learning"},
    # ── Admin Console ──
    {"id": "admin_view_dashboard",     "name": "Admin Dashboard",       "description": "View admin dashboard",         "category": "admin",   "code": "admin.view.dashboard",           "module_id": "adminconsole"},
    {"id": "admin_manage_users",       "name": "Manage Users",          "description": "Create/edit/deactivate users", "category": "admin",   "code": "admin.manage.users",             "module_id": "adminconsole"},
    {"id": "admin_manage_roles",       "name": "Manage Roles",          "description": "Configure roles & permissions","category": "admin",   "code": "admin.manage.roles",             "module_id": "adminconsole"},
    {"id": "admin_view_analytics",     "name": "View Analytics",        "description": "Access system analytics",      "category": "reports", "code": "admin.view.analytics",           "module_id": "adminconsole"},
    {"id": "admin_view_audit_logs",    "name": "Audit Logs",            "description": "Access audit trail",           "category": "admin",   "code": "admin.view.auditlogs",           "module_id": "adminconsole"},
    {"id": "admin_manage_billing",     "name": "Billing & Plan",        "description": "Manage subscription & billing","category": "admin",   "code": "admin.manage.billing",           "module_id": "adminconsole"},
    # ── Settings ──
    {"id": "settings_org",             "name": "Org Settings",          "description": "Configure organization settings","category": "admin", "code": "settings.org",                   "module_id": "settings"},
    {"id": "settings_theme",           "name": "Theme Settings",        "description": "Customize branding/theme",     "category": "admin",   "code": "settings.theme",                 "module_id": "settings"},
    {"id": "settings_language",        "name": "Language Settings",     "description": "Configure language options",   "category": "admin",   "code": "settings.language",              "module_id": "settings"},
    {"id": "settings_notifications",   "name": "Notification Settings", "description": "Configure notifications",      "category": "team",    "code": "settings.notifications",         "module_id": "settings"},
    {"id": "settings_helpdesk",        "name": "Help Desk",             "description": "Manage support settings",      "category": "admin",   "code": "settings.helpdesk",              "module_id": "settings"},
]


async def seed_permissions() -> int:
    """
    Idempotent — inserts permissions that don't exist yet.
    Returns count of newly added permissions.
    """
    collection = get_permissions_collection()
    added = 0
    for data in PERMISSION_SEED_DATA:
        existing = await collection.find_one({"id": data["id"]})
        if not existing:
            await collection.insert_one(data)
            added += 1
    return added