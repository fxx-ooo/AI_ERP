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
    rows = await run_sync(repo.list_all)
    # 每域 A/B 两行都返回（与 mock 契约一致）：前端需看到 B 槽 pending/switch
    # 判定切换门禁，只回活跃槽会让「未追平拦截」提示永远不出现。
    items = []
    for r in sorted(rows, key=lambda x: (x.domain, x.index_slot)):
        items.append({
            "domain": r.domain, "index_slot": r.index_slot,
            "embedding_model": r.embedding_model, "collection_name": r.collection_name,
            "watermark": r.watermark,
            "last_synced_at": r.last_synced_at.isoformat() if r.last_synced_at else None,
            "pending_count": r.pending_count, "is_active": bool(r.is_active),
            "switch_allowed": bool(r.switch_allowed),
            "last_switch_at": r.last_switch_at.isoformat() if r.last_switch_at else None,
        })
    return ok(items)


@router.post("/rebuild")
async def rebuild(payload: dict, principal: Principal = Depends(require_perm("perm:index:manage")),
                  sys=Depends(get_sys_session)):
    """真实按域重建：重算该域全部切片向量并 upsert 到目标槽，回写水位。

    重建口径与 scripts/seed_kb_vectors.py 一致（同一 Embedding + collection 命名），
    但在线执行并返回真实处理片数，不再是只发号码牌的受理回执。
    """
    from app.contracts.errors import ValidationError, ErrorCode
    from app.core.logging import get_trace_id
    domain = str(payload.get("domain") or "").strip()
    slot = payload.get("index_slot", "B")
    if not domain or slot not in ("A", "B"):
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"domain": domain, "index_slot": slot})
    svc = _svc(sys)
    try:
        task = await svc.rebuild(principal, domain, slot)
    except RuntimeError:
        from app.contracts.errors import InternalError
        raise InternalError(details={"reason": "rebuild deps unavailable"})
    await build_audit_service(sys).record(AuditEvent(
        user_id=principal.user_id, username=principal.username,
        event_type="index", action="rebuild", result="success",
        request_summary=f"domain={domain} slot={slot} chunks={task.processed}",
        trace_id=principal.trace_id,
    ))
    return ok({**task.model_dump(), "domain": domain, "index_slot": slot,
               "trace_id": get_trace_id() or "-"})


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
