"""M08 索引与缓存运维路由（08 M08）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.contracts.dto import Principal
from app.core.async_bridge import run_sync
from app.core.container import build_index_service, build_audit_service, get_sys_session
from app.core.deps import require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/admin/index", tags=["M08-索引运维"])


def _svc(sys):
    return build_index_service(sys, audit=build_audit_service(sys))


@router.get("/watermarks")
async def watermarks(domain: str = "purchase", principal: Principal = Depends(require_perm("perm:index:manage")),
                     sys=Depends(get_sys_session)):
    status = await _svc(sys).status(domain)
    return ok(status.model_dump())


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
