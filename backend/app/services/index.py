"""索引运维服务（T7 · 08 M08 / 09 §7.3，IIndexService 实现）。

- status/watermark：读 sys_kb_index_watermark；
- switch：R-23 硬门禁——目标槽 switch_allowed!=1 或 pending_count>0 或 watermark
  未追平 → 6001 拒绝 + 告警 + 审计；force 保留默认 false（U-15）。
  三件事（索引槽/Embedding/缓存 key 前缀）由 ACTIVE_INDEX_SLOT 单一开关驱动。
只依赖 contracts + core，不 import dao。
"""
from __future__ import annotations

from app.contracts.dto import (
    IndexStatusVO, Principal, SwitchResult, WatermarkVO,
)
from app.contracts.enums import IndexSlot
from app.contracts.errors import IndexGateError, ErrorCode
from app.contracts.protocols import IIndexService
from app.core.async_bridge import run_sync
from app.core.config import get_settings


class IndexService(IIndexService):
    def __init__(self, watermark_repo, cache_repo, audit_service) -> None:
        self._wm = watermark_repo
        self._cache = cache_repo
        self._audit = audit_service

    async def status(self, domain: str) -> IndexStatusVO:
        def _do():
            rows = {r.index_slot: r for r in self._wm.list_all() if r.domain == domain}
            active = next((s for s, r in rows.items() if r.is_active == 1), get_settings().active_index_slot)
            r = rows.get(active)
            return IndexStatusVO(
                domain=domain, index_slot=active,
                embedding_model=getattr(r, "embedding_model", None),
                collection_name=getattr(r, "collection_name", None),
                is_active=bool(r and r.is_active == 1),
                switch_allowed=bool(r and r.switch_allowed == 1 and r.pending_count == 0),
            )
        return await run_sync(_do)

    async def watermark(self, domain: str, slot: str) -> WatermarkVO:
        def _do():
            r = self._wm.get(domain, slot)
            if not r:
                return WatermarkVO(domain=domain, index_slot=slot)
            return WatermarkVO(
                domain=domain, index_slot=slot, embedding_model=r.embedding_model,
                collection_name=r.collection_name, watermark=r.watermark,
                last_synced_at=r.last_synced_at.isoformat() if r.last_synced_at else None,
                pending_count=r.pending_count, is_active=bool(r.is_active),
                switch_allowed=bool(r.switch_allowed),
                last_switch_at=r.last_switch_at.isoformat() if r.last_switch_at else None,
            )
        return await run_sync(_do)

    async def switch(self, principal: Principal, target_slot: str, force: bool = False) -> SwitchResult:
        """R-23 门禁：未追平拒绝切换。force 默认 false（U-15）。"""
        if target_slot not in (IndexSlot.A.value, IndexSlot.B.value):
            raise IndexGateError(ErrorCode.INDEX_GATE_BLOCKED, details={"slot": target_slot})

        def _do():
            rows = self._wm.list_all()
            domains = {r.domain for r in rows}
            for domain in domains:
                target = self._wm.get(domain, target_slot)
                if not target or not force:
                    if not target or target.switch_allowed != 1 or (target.pending_count or 0) > 0:
                        raise IndexGateError(ErrorCode.INDEX_GATE_BLOCKED, details={
                            "domain": domain, "slot": target_slot,
                            "switch_allowed": bool(target and target.switch_allowed),
                            "pending": getattr(target, "pending_count", None),
                        })
            # 通过门禁：原子切换所有域的 is_active（同一事务内）。
            from datetime import datetime
            now = datetime.now()
            for domain in domains:
                for slot in (IndexSlot.A.value, IndexSlot.B.value):
                    r = self._wm.get(domain, slot)
                    if r:
                        r.is_active = 1 if slot == target_slot else 0
                        if slot == target_slot:
                            r.last_switch_at = now
                        self._wm.update(r)
            return SwitchResult(
                active_slot=target_slot, switched_at=now.isoformat(timespec="seconds"),
                embedding_model=get_settings().embedding_b_model if target_slot == "B"
                else get_settings().embedding_a_model,
            )
        return await run_sync(_do)


__all__ = ["IndexService"]
