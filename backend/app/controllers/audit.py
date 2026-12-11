"""M10 审计路由（08 M10）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from sqlalchemy import select

from app.contracts.dto import AuditQuery, Principal
from app.core.async_bridge import run_sync
from app.core.container import build_audit_service, get_sys_session, make_audit_repo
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


@router.get("/logs/{log_id}")
async def log_detail(log_id: int, principal: Principal = Depends(require_perm("perm:audit:view")),
                     sys=Depends(get_sys_session)):
    repo = make_audit_repo(sys)
    row = await run_sync(repo.get, log_id)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    cols = [c.key for c in row.__table__.columns]
    return ok({c: (getattr(row, c).isoformat() if hasattr(getattr(row, c), "isoformat") else getattr(row, c)) for c in cols})


@router.post("/exports/init")
async def export_init(payload: dict, principal: Principal = Depends(require_perm("perm:audit:view")),
                      sys=Depends(get_sys_session)):
    """审计导出初始化（一期返回任务受理回执，文件生成走后续异步，不阻塞页面）。"""
    import uuid
    task_id = f"audit-export-{uuid.uuid4().hex[:12]}"
    return ok({"task_id": task_id, "status": "accepted", "scope": payload.get("scope", "all")})
