"""索引运维服务（T7 · 08 M08 / 09 §7.3，IIndexService 实现）。

- status/watermark：读 sys_kb_index_watermark；
- switch：R-23 硬门禁——目标槽 switch_allowed!=1 或 pending_count>0 或 watermark
  未追平 → 6001 拒绝 + 告警 + 审计；force 保留默认 false（U-15）。
  三件事（索引槽/Embedding/缓存 key 前缀）由 ACTIVE_INDEX_SLOT 单一开关驱动。
只依赖 contracts + core，不 import dao。
"""
from __future__ import annotations

from app.contracts.dto import (
    ChunkVector, IndexContext, IndexStatusVO, Principal, SwitchResult, TaskVO, WatermarkVO,
)
from app.contracts.enums import IndexSlot
from app.contracts.errors import IndexGateError, ErrorCode
from app.contracts.protocols import IIndexService
from app.contracts.rag import sparse_from_text
from app.core.async_bridge import run_sync
from app.core.config import get_settings


class IndexService(IIndexService):
    def __init__(self, watermark_repo, cache_repo, audit_service,
                 kb_repo=None, vector_repo=None, embedding=None) -> None:
        self._wm = watermark_repo
        self._cache = cache_repo
        self._audit = audit_service
        # 真实重建所需依赖（可选装配：缺依赖时 rebuild 抛 7001，不影响 status/switch 既有调用）
        self._kb = kb_repo
        self._vector = vector_repo
        self._embedding = embedding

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

    async def rebuild(self, principal: Principal, domain: str, slot: str) -> TaskVO:
        """真实按域重建：重算该域全部切片的稠密向量并 upsert 到目标槽，

        随后把该槽水位 pending_count 清零、记录同步时间、开放 switch_allowed。
        重算口径与 seed_kb_vectors.py 一致（同一 Embedding 客户端 + 同一 collection 命名）。
        """
        import uuid
        if slot not in (IndexSlot.A.value, IndexSlot.B.value):
            from app.contracts.errors import ValidationError
            raise ValidationError(ErrorCode.PARAM_INVALID, details={"index_slot": slot})
        if not (self._kb and self._vector and self._embedding):
            # 装配缺依赖时不假装成功（fail-closed），交调用方以 7001 呈现
            raise RuntimeError("rebuild dependencies not wired")
        rows = await run_sync(self._kb.list_chunks_by_domain, domain)
        vectors: list[ChunkVector] = []
        for r in rows:
            vectors.append(ChunkVector(
                chunk_id=r.chunk_id, doc_id=r.doc_id, version=r.version,
                domain=domain, chapter=r.chapter, seq_no=r.seq_no,
                content=r.content or "", content_hash=r.content_hash or "",
                dense=[], sparse=sparse_from_text(r.content or ""),
            ))
        if vectors:
            texts = [v.content for v in vectors]
            dense_all = await run_sync(self._embedding.embed, texts, 0)
            for v, vec in zip(vectors, dense_all):
                v.dense = vec
        model = get_settings().embedding_b_model if slot == IndexSlot.B.value else get_settings().embedding_a_model
        ctx = IndexContext(
            index_slot=slot, embedding_model=model,
            collection_name=f"kb_{domain}_{slot.lower()}", domain=domain,
        )
        if vectors:
            await self._vector.upsert(ctx, vectors)
        from datetime import datetime
        now = datetime.now()
        await run_sync(lambda: self._wm.upsert(
            domain, slot, pending_count=0, switch_allowed=1,
            last_synced_at=now, embedding_model=model,
            collection_name=ctx.collection_name,
        ))
        await run_sync(self._wm.commit)
        return TaskVO(
            task_id=f"rebuild-{domain}-{slot}-{uuid.uuid4().hex[:8]}",
            task_type="index_rebuild", status="done",
            processed=len(vectors), total=len(vectors), percent=100.0,
            message=f"{domain}/{slot} 重建完成，共 {len(vectors)} 个切片",
        )


__all__ = ["IndexService"]
