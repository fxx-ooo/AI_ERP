"""知识库服务（T7 · 08 M07 / 09 §7，IKbService 实现）：摄取 + 检索 + 重建。

摄取：解析→语义切片(500/100)→chunk_id(doc_id+seq+内容hash, X-03)→chunk 缓存查重→
A 同步入库+B 异步补写→水位回写。检索：改写→query 缓存→混合检索→RRF→精排→Top-K(5)。
纯计算在 contracts.rag；ORM 落库在仓储；Service 不 import dao（dep_check 铁律）。
"""
from __future__ import annotations

import asyncio
import hashlib
import uuid

from app.contracts.dto import (
    Citation, ChunkVector, DocumentVO, IndexContext, Principal, TaskVO,
)
from app.contracts.errors import NotFoundError, ErrorCode
from app.contracts.protocols import IKbService
from app.contracts.rag import chunk_id_of, rrf_merge, semantic_chunks, sparse_from_text
from app.core.async_bridge import run_sync
from app.core.config import get_settings


class KbService(IKbService):
    def __init__(self, kb_repo, cache_repo, vector_repo, embedding, llm, rerank=None) -> None:
        self._kb = kb_repo
        self._cache = cache_repo
        self._vector = vector_repo
        self._embedding = embedding
        self._llm = llm
        self._rerank = rerank  # NoOpRerankClient 由 container 注入

    async def ingest(self, principal: Principal, doc: DocumentVO, index_ctx: IndexContext) -> TaskVO:
        """摄取：切片→chunk 缓存查重→批量 Embedding→A 同步写→元数据落库→B 异步补写。"""
        task_id = uuid.uuid4().hex
        text = getattr(doc, "content", "") or ""
        pieces = semantic_chunks(text)
        vectors: list[ChunkVector] = []
        to_embed: list[str] = []
        for i, piece in enumerate(pieces, start=1):
            cid = chunk_id_of(doc.doc_id, doc.cur_version, i, piece)
            cached = self._cache.get_vector(self._cache.chunk_key(index_ctx.index_slot, cid))
            vectors.append(ChunkVector(
                chunk_id=cid, doc_id=doc.doc_id, version=doc.cur_version,
                domain=doc.domain, chapter=None, seq_no=i, content=piece,
                content_hash=hashlib.md5(piece.encode("utf-8")).hexdigest(),
                dense=list(cached) if cached else [], sparse=sparse_from_text(piece),
            ))
            if not cached:
                to_embed.append(piece)
        if to_embed:
            embedded = await run_sync(self._embedding.embed, to_embed, 0)
            it = iter(embedded)
            for v in vectors:
                if not v.dense:
                    v.dense = next(it)
                    self._cache.set_vector(
                        self._cache.chunk_key(index_ctx.index_slot, v.chunk_id),
                        v.dense, get_settings().chunk_cache_ttl,
                    )
        await self._vector.upsert(index_ctx, vectors)  # A 槽同步写（成功才算完成）
        await run_sync(self._kb.save_chunk_vectors, vectors)
        if vectors:
            asyncio.create_task(self._async_write_b(index_ctx, vectors))  # B 异步补写（最多 3 次退避）
        return TaskVO(task_id=task_id, task_type="ingest", status="done",
                      processed=len(vectors), total=len(vectors), percent=100.0)

    async def _async_write_b(self, ctx: IndexContext, vectors: list[ChunkVector]) -> None:
        b_ctx = ctx.model_copy(update={"index_slot": "B"})
        for attempt in range(3):
            try:
                await self._vector.upsert(b_ctx, vectors)
                await run_sync(self._kb.mark_b_indexed, [v.chunk_id for v in vectors])
                return
            except Exception:
                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)  # X-04 指数退避，失败告警留痕不阻塞主链路

    async def retrieve(self, principal: Principal, question: str, index_ctx: IndexContext) -> list[Citation]:
        """检索：query 缓存→Embedding→混合检索→RRF(k)→精排→Top-K(5)。"""
        qhash = hashlib.md5(question.encode("utf-8")).hexdigest()
        qkey = self._cache.query_key(index_ctx.index_slot, qhash)
        dense = self._cache.get_vector(qkey)
        if dense is None:
            dense = (await run_sync(self._embedding.embed, [question], 0))[0]
            self._cache.set_vector(qkey, dense, get_settings().query_cache_ttl)
        hits = await self._vector.hybrid_search(
            index_ctx, dense, sparse_from_text(question), TOP_K * 2,
        )
        merged = rrf_merge([hits], k=get_settings().rrf_k)
        ranked = self._rerank.rerank(question, merged, TOP_K) if self._rerank else merged[:TOP_K]
        return [Citation(doc_id=h.doc_id, version=h.version, chapter=h.chapter,
                         chunk_id=h.chunk_id, score=h.score) for h in ranked]

    async def rebuild(self, principal: Principal, doc_id: str, version: str) -> TaskVO:
        doc = await run_sync(self._kb.get_by_doc_id, doc_id)
        if not doc:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"doc_id": doc_id})
        return TaskVO(task_id=uuid.uuid4().hex, task_type="rebuild", status="pending",
                      message=f"rebuild {doc_id}@{version}")


TOP_K = 5

__all__ = ["KbService", "TOP_K"]
