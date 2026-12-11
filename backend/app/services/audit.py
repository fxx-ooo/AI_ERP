"""审计服务（T6 · 09 §6 L5 / §11.2，IAuditService 实现）。

- record：写 sys_audit_log；request_summary 截断 200 字（X-18），不记回答正文/逐轮对话；
- 越权不告警仅留痕（T-27），result=deny + perm_layer；
- 审计写入失败必须告警且不静默吞掉（09 §6）——但审计失败不能阻断主业务，
  用 logger.error 告警（生产接告警渠道），不抛给调用方；
- 只依赖 contracts + core（IAuditRepository 抽象），不 import dao。
"""
from __future__ import annotations

import csv
import io
import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from app.contracts.dto import AuditEvent, AuditLogVO, AuditQuery, Page, Principal
from app.contracts.protocols import IAuditService
from app.core.async_bridge import run_sync
from app.core.config import get_settings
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

    async def export(self, principal: Principal, fmt: str, filters: dict) -> dict:
        """真实导出审计日志：落盘 CSV/JSON，记录任务元数据供下载端点取用。

        - 字段白名单由仓储固定（不含回答正文/逐轮对话），脱敏沿用 record 口径；
        - 导出文件写入 EXPORT_DIR（默认 backend/exports），文件名随机不可猜；
        - 任务元数据（文件名/格式/过期时间）存 Redis，TTL 与文件清理一致。
        """
        fmt = (fmt or "csv").lower()
        if fmt not in ("csv", "json"):
            from app.contracts.errors import ValidationError, ErrorCode
            raise ValidationError(ErrorCode.PARAM_INVALID, details={"format": fmt})
        allowed = {"user_id", "username", "event_type", "action", "tool_name", "result", "trace_id"}
        cond = {k: v for k, v in (filters or {}).items() if k in allowed and v not in (None, "")}
        rows = await run_sync(lambda: self._repo.export_rows(cond))

        base = Path(get_settings().export_dir)
        if not base.is_absolute():
            # 相对路径锚定到 backend 根（与服务工作目录解耦）
            base = Path(__file__).resolve().parents[2] / base
        base.mkdir(parents=True, exist_ok=True)
        task_id = f"audit-export-{uuid.uuid4().hex[:12]}"
        filename = f"{task_id}.{fmt}"
        path = base / filename
        if fmt == "csv":
            buf = io.StringIO()
            cols = list(self._repo.EXPORT_COLUMNS)
            writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
            writer.writeheader()
            for r in rows:
                writer.writerow({k: ("" if r.get(k) is None else r[k]) for k in cols})
            # UTF-8 BOM：Excel 直接打开中文不乱码
            path.write_text("\ufeff" + buf.getvalue(), encoding="utf-8")
        else:
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

        ttl = 3600
        meta = {
            "task_id": task_id, "filename": filename, "format": fmt,
            "row_count": len(rows), "requested_by": principal.username,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "expire_at": (datetime.now() + timedelta(seconds=ttl)).isoformat(timespec="seconds"),
        }
        from app.core.container import _make_cache
        _make_cache().set_json(f"audit:export:{task_id}", meta, ttl)
        return {**meta, "status": "done", "download_url": f"/api/v1/audit/exports/{task_id}/download"}


def _to_vo(row) -> dict:
    out = {}
    for k in AuditLogVO.model_fields:
        v = getattr(row, k, None)
        if hasattr(v, "isoformat"):
            v = v.isoformat()
        out[k] = v
    return out


__all__ = ["AuditService"]
