"""M08 索引与缓存运维路由（08 M08）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.contracts.dto import AuditEvent, Principal
from app.core.async_bridge import run_sync
from app.core.container import build_index_service, build_audit_service, get_sys_session
from app.core.deps import require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/admin/index", tags=["M08-索引运维"])


def _svc(sys):
    return build_index_service(sys, audit=build_audit_service(sys))


@router.get("/watermarks")
async def watermarks(principal: Principal = Depends(require_perm("perm:index:manage")),
                     sys=Depends(get_sys_session)):
    """所有业务域的索引水位状态（前端按 {items,total} 消费，经 http.js asList 归一化）。

    域清单取系统库 sys_kb_index_watermark 的去重 domain，不硬编码，
    避免新增业务域后前端漏显。
    """
    from app.core.container import make_watermark_repo
    from app.core.async_bridge import run_sync
    repo = make_watermark_repo(sys)
    domains = await run_sync(lambda: sorted({r.domain for r in repo.list_all()}))
    svc = _svc(sys)
    items = [await svc.status(d) for d in domains]
    return ok([i.model_dump() for i in items])


@router.post("/rebuild")
async def rebuild(payload: dict, principal: Principal = Depends(require_perm("perm:index:manage")),
                  sys=Depends(get_sys_session)):
    """索引重建受理（一期异步回执：真实重建由 scripts/seed_kb_vectors.py 离线执行）。

    这里只做门禁校验（目标域合法）+ 生成受理编号并审计，避免同步重建阻塞请求；
    与知识库摄取任务、审计导出的「受理回执」模式保持一致。
    """
    from app.contracts.errors import ValidationError, ErrorCode
    from app.core.logging import get_trace_id
    domain = payload.get("domain", "purchase")
    slot = payload.get("index_slot", "B")
    if not domain or slot not in ("A", "B"):
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"domain": domain, "index_slot": slot})
    task_id = f"rebuild-{domain}-{slot}-{principal.user_id}"
    await build_audit_service(sys).record(AuditEvent(
        user_id=principal.user_id, username=principal.username,
        event_type="index", action="rebuild", result="success",
        request_summary=f"domain={domain} slot={slot}", trace_id=principal.trace_id,
    ))
    return ok({"task_id": task_id, "domain": domain, "index_slot": slot,
               "status": "accepted", "trace_id": get_trace_id() or "-"})


@router.post("/switch")
async def switch(payload: dict, principal: Principal = Depends(require_perm("perm:index:manage")),
                 sys=Depends(get_sys_session)):
    result = await _svc(sys).switch(principal, payload.get("target_slot", "B"), bool(payload.get("force", False)))
    return ok(result.model_dump())


@router.get("/cache/stats")
async def cache_stats(principal: Principal = Depends(require_perm("perm:index:manage")),
                      sys=Depends(get_sys_session)):
    from app.core.container import _make_cache
    return ok(_make_cache().cache_stats())


@router.delete("/cache")
async def clear_cache(prefix: str = "emb:", principal: Principal = Depends(require_perm("perm:index:manage")),
                      sys=Depends(get_sys_session)):
    from app.core.container import _make_cache
    n = _make_cache().clear_prefix(prefix)
    return ok({"cleared": n})
