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
    """真实导出：按过滤条件生成 CSV/JSON 文件并返回下载地址（不再发空头回执）。"""
    from app.contracts.errors import ValidationError, ErrorCode
    fmt = str(payload.get("format") or "csv").lower()
    if fmt not in ("csv", "json"):
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"format": fmt})
    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"filters": "object required"})
    result = await build_audit_service(sys).export(principal, fmt, filters)
    return ok(result)


@router.get("/exports/{task_id}/download")
async def export_download(task_id: str,
                          principal: Principal = Depends(require_perm("perm:audit:view"))):
    """下载已生成的导出文件；文件名从任务元数据取，杜绝路径穿越。"""
    from pathlib import Path
    from fastapi.responses import FileResponse
    from app.contracts.errors import NotFoundError, ErrorCode
    from app.core.container import _make_cache
    from app.core.config import get_settings
    meta = _make_cache().get_json(f"audit:export:{task_id}")
    if not meta:
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"task_id": task_id})
    base = Path(get_settings().export_dir)
    if not base.is_absolute():
        base = Path(__file__).resolve().parents[2] / base
    path = base / meta["filename"]  # 文件名来自服务端元数据，非用户输入
    if not path.is_file():
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"file": "expired"})
    media = "text/csv; charset=utf-8" if meta["format"] == "csv" else "application/json; charset=utf-8"
    return FileResponse(path, media_type=media, filename=meta["filename"])
