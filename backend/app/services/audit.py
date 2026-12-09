"""审计服务（T6 · 09 §6 L5 / §11.2，IAuditService 实现）。

- record：写 sys_audit_log；request_summary 截断 200 字（X-18），不记回答正文/逐轮对话；
- 越权不告警仅留痕（T-27），result=deny + perm_layer；
- 审计写入失败必须告警且不静默吞掉（09 §6）——但审计失败不能阻断主业务，
  用 logger.error 告警（生产接告警渠道），不抛给调用方；
- 只依赖 contracts + core（IAuditRepository 抽象），不 import dao。
"""
from __future__ import annotations

import logging

from app.contracts.dto import AuditEvent, AuditLogVO, AuditQuery, Page, Principal
from app.contracts.protocols import IAuditService
from app.core.async_bridge import run_sync
from app.core.logging import redact

log = logging.getLogger("aierp.audit")
SUMMARY_MAX = 200


class AuditService(IAuditService):
    def __init__(self, audit_repo) -> None:
        self._repo = audit_repo

    def _record_sync(self, event: AuditEvent) -> None:
        data = event.model_dump()
        if data.get("request_summary"):
            data["request_summary"] = redact(data["request_summary"], SUMMARY_MAX)
        self._repo.append(event.model_copy(update={"request_summary": data["request_summary"]}))

    async def record(self, event: AuditEvent) -> None:
        try:
            await run_sync(self._record_sync, event)
        except Exception as exc:
            # L5 失败不静默：告警留痕，但不阻断主链路（审计不得成为单点）。
            log.error("AUDIT_WRITE_FAILED", extra={"err": str(exc), "trace_id": event.trace_id})

    async def query(self, principal: Principal, cond: AuditQuery) -> Page[AuditLogVO]:
        def _q():
            filters = {
                k: v for k, v in cond.model_dump().items()
                if k in {"user_id", "username", "event_type", "action", "tool_name", "result", "trace_id"}
                and v not in (None, "")
            }
            page = self._repo.paginate(filters=filters)
            return Page[AuditLogVO](
                items=[AuditLogVO.model_validate(_to_vo(r)) for r in page.items],
                total=page.total, page=page.page, page_size=page.page_size, has_more=page.has_more,
            )
        return await run_sync(_q)


def _to_vo(row) -> dict:
    out = {}
    for k in AuditLogVO.model_fields:
        v = getattr(row, k, None)
        if hasattr(v, "isoformat"):
            v = v.isoformat()
        out[k] = v
    return out


__all__ = ["AuditService"]
