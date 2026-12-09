"""M10 审计路由（08 M10）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.contracts.dto import AuditQuery, Principal
from app.core.container import build_audit_service, get_sys_session
from app.core.deps import require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/audit", tags=["M10-审计"])


@router.get("/logs")
async def query_logs(params: AuditQuery = Depends(), principal: Principal = Depends(require_perm("perm:audit:view")),
                     sys=Depends(get_sys_session)):
    result = await build_audit_service(sys).query(principal, params)
    return ok(result.model_dump())


@router.get("/deny-events")
async def deny_events(params: AuditQuery = Depends(), principal: Principal = Depends(require_perm("perm:audit:view")),
                      sys=Depends(get_sys_session)):
    params.result = "deny"
    result = await build_audit_service(sys).query(principal, params)
    return ok(result.model_dump())
