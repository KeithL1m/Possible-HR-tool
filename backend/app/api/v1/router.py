from fastapi import APIRouter

from app.api.v1.endpoints import (
    attendance,
    audit_logs,
    auth,
    departments,
    dev_mailbox,
    employees,
    health,
    leave,
    leave_types,
    notifications,
    organizations,
    overtime,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["organizations"])
api_router.include_router(departments.router, prefix="/departments", tags=["departments"])
api_router.include_router(employees.router, prefix="/employees", tags=["employees"])
api_router.include_router(attendance.router, prefix="/attendance", tags=["attendance"])
api_router.include_router(overtime.router, prefix="/overtime-requests", tags=["overtime"])
api_router.include_router(leave.router, prefix="/leave-requests", tags=["leave"])
api_router.include_router(leave_types.router, prefix="/leave-types", tags=["leave-types"])
api_router.include_router(audit_logs.router, prefix="/audit-logs", tags=["audit-logs"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(dev_mailbox.router, prefix="/dev-mailbox", tags=["dev-mailbox"])
