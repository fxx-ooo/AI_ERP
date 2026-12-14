"""知识库服务（T7 · 08 M07 / 09 §7，IKbService 实现）：摄取 + 检索 + 重建。

摄取：解析→语义切片(500/100)→chunk_id(doc_id+seq+内容hash, X-03)→chunk 缓存查重→
A 同步入库+B 异步补写→水位回写。检索：改写→query 缓存→混合检索→RRF→精排→Top-K(5)。
纯计算在 contracts.rag；ORM 落库在仓储；Service 不 import dao（dep_check 铁律）。
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import uuid

log = logging.getLogger("aierp.kb")

from app.contracts.dto import (
    Citation, ChunkVector, DocumentVO, Hit, IndexContext, Principal, TaskVO,
)
from app.contracts.errors import NotFoundError, ErrorCode
from app.contracts.protocols import IKbService
from app.contracts.rag import chunk_id_of, rrf_merge, semantic_chunks, sparse_from_text
from app.core.async_bridge import run_sync
from app.core.config import get_settings

TOP_K = 5  # RAG 溯源 Top-K（R-19）；放顶部供方法默认参数求值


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

    async def _search(self, question: str, index_ctx: IndexContext | list[IndexContext],
                      top_k: int = TOP_K) -> tuple[list[Hit], bool]:
        """检索内核：query 缓存→Embedding→混合检索→RRF(k)→精排→Top-K。

        index_ctx 可为单个域或域列表（聊天链路跨业务域检索，Principal 无单一 domain
        字段；检索预览仍传单域）。多域时 query embedding 只算一次，各域分别检索后
        RRF 合并——满足 FR-04 业务域级权限下的全库知识问答。
        返回 (命中 Hit 列表, 是否命中缓存)。
        """
        ctxs = index_ctx if isinstance(index_ctx, list) else [index_ctx]
        primary = ctxs[0]
        qhash = hashlib.md5(question.encode("utf-8")).hexdigest()
        qkey = self._cache.query_key(primary.index_slot, qhash)
        dense = self._cache.get_vector(qkey)
        cache_hit = dense is not None
        if dense is None:
            dense = (await run_sync(self._embedding.embed, [question], 0))[0]
            self._cache.set_vector(qkey, dense, get_settings().query_cache_ttl)
        sparse = sparse_from_text(question)
        per_domain_hits = []
        for ctx in ctxs:
            try:
                per_domain_hits.append(await self._vector.hybrid_search(
                    ctx, dense, sparse, top_k * 2,
                ))
            except Exception:
                # 单域 collection 不存在（如该域未灌向量）不应让整次检索失败（X-04 降级留痕）
                log.warning("hybrid_search failed for domain=%s", ctx.domain, exc_info=True)
        merged = rrf_merge(per_domain_hits, k=get_settings().rrf_k)
        ranked = self._rerank.rerank(question, merged, top_k) if self._rerank else merged[:top_k]
        return ranked, cache_hit

    async def retrieve(self, principal: Principal, question: str,
                       index_ctx: IndexContext | list[IndexContext]) -> list[Citation]:
        """RAG 主链路检索：返回溯源 Citation（不含正文，契约稳定）。"""
        ranked, _ = await self._search(question, index_ctx)
        return [Citation(doc_id=h.doc_id, version=h.version, chapter=h.chapter,
                         chunk_id=h.chunk_id, score=h.score) for h in ranked]

    async def retrieve_rag(self, principal: Principal, question: str,
                           index_ctx: IndexContext | list[IndexContext],
                           top_k: int = TOP_K) -> tuple[list[Citation], list[Hit]]:
        """RAG 生成用：一次检索同时返回 Citation（出参来源）与 Hit（含正文，注入 P02）。

        此前 chat_graph 用 retrieve() 只拿 Citation（doc_id/chapter 无正文），
        P02 prompt 里模型看不到任何知识片段内容，只能回答"未找到依据"——
        这是 RAG 恒空的根因。本方法让生成链路拿到正文，Citation 契约仍稳定。
        """
        ranked, _ = await self._search(question, index_ctx, top_k)
        citations = [Citation(doc_id=h.doc_id, version=h.version, chapter=h.chapter,
                              chunk_id=h.chunk_id, score=h.score) for h in ranked]
        return citations, ranked

    async def retrieve_hits(self, principal: Principal, question: str,
                            index_ctx: IndexContext | list[IndexContext], top_k: int = TOP_K) -> dict:
        """知识库检索预览：返回带正文/双路得分/缓存状态的结构化结果。

        与 retrieve 共用检索内核，仅出参形态不同，杜绝两套检索口径漂移。
        """
        started = time.perf_counter()
        ranked, cache_hit = await self._search(question, index_ctx, top_k)
        return {
            "hits": [h.model_dump() for h in ranked],
            "index_slot": (index_ctx[0] if isinstance(index_ctx, list) else index_ctx).index_slot,
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
            "cache_hit": cache_hit,
        }

    async def rebuild(self, principal: Principal, doc_id: str, version: str) -> TaskVO:
        doc = await run_sync(self._kb.get_by_doc_id, doc_id)
        if not doc:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"doc_id": doc_id})
        return TaskVO(task_id=uuid.uuid4().hex, task_type="rebuild", status="pending",
                      message=f"rebuild {doc_id}@{version}")

    # ------------------------------------------------------------------
    # 长任务机：Init / Step / Poll / Cancel（状态存 Redis，跨请求可续跑）。
    # 前端 M07「文档处理」页按序调用；Step 真做切片→Embedding→A 同步写→B 异步补。
    # ------------------------------------------------------------------
    _TASK_TTL = 3600  # 任务快照 1 小时过期（U-15 有界）

    @staticmethod
    def _task_vo(state: dict) -> TaskVO:
        total = int(state.get("total", 0))
        processed = int(state.get("processed", 0))
        percent = round(processed * 100 / total, 1) if total else 0.0
        return TaskVO(
            task_id=state["task_id"], task_type=state.get("task_type", "kb_ingest"),
            status=state.get("status", "pending"), processed=processed, total=total,
            percent=percent, has_more=processed < total,
            message=state.get("message"), errors=state.get("errors", []),
            created_at=state.get("created_at"), expire_at=state.get("expire_at"),
        )

    async def ingest_init(self, principal: Principal, doc_id: str,
                          batch_size: int, index_ctx: IndexContext) -> TaskVO:
        """Init：校验文档→读取真实正文→语义切片→落任务快照（pending）。"""
        doc = await run_sync(self._kb.get_by_doc_id, doc_id)
        if not doc:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"doc_id": doc_id})
        version = getattr(doc, "cur_version", None) or await run_sync(self._kb.latest_version, doc_id) or "V1.0"
        content = await run_sync(self._kb.version_content, doc_id, version) or ""
        pieces = semantic_chunks(content)
        if not pieces and content.strip():
            # 短文档兜底：整篇作为一个语义单元（种子文档正文普遍 <100 字，
            # 通用 semantic_chunks 的 100 字下限会切出 0 片，摄取不应空转）。
            pieces = [content.strip()]
        from datetime import datetime, timedelta
        now = datetime.now()
        state = {
            "task_id": uuid.uuid4().hex, "task_type": "kb_ingest", "status": "pending",
            "doc_id": doc_id, "domain": doc.domain, "version": version,
            "index_slot": index_ctx.index_slot, "batch_size": max(1, int(batch_size or 50)),
            "pieces": pieces, "processed": 0, "total": len(pieces), "errors": [],
            "message": f"任务已创建，待处理 {len(pieces)} 个切片",
            "created_at": now.isoformat(timespec="seconds"),
            "expire_at": (now + timedelta(seconds=self._TASK_TTL)).isoformat(timespec="seconds"),
        }
        self._cache.save_task(state["task_id"], state, self._TASK_TTL)
        return self._task_vo(state)

    async def ingest_step(self, task_id: str) -> TaskVO:
        """Step：取一批切片→Embedding→A 同步写→落元数据→B 异步补，推进游标。"""
        state = self._cache.get_task(task_id)
        if not state:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"task_id": task_id})
        if state.get("status") in ("expired", "done"):
            return self._task_vo(state)
        pieces = state.get("pieces", [])
        processed = int(state.get("processed", 0))
        if processed >= len(pieces):
            state["status"] = "done"
            state["message"] = "全部切片处理完成"
            self._cache.save_task(task_id, state, self._TASK_TTL)
            return self._task_vo(state)

        batch = pieces[processed:processed + int(state.get("batch_size", 50))]
        from app.contracts.dto import IndexContext
        ctx = IndexContext(
            index_slot=state.get("index_slot", "A"),
            embedding_model=get_settings().embedding_a_model,
            collection_name=f"kb_{state['domain']}_{state.get('index_slot', 'A')}",
            domain=state["domain"],
        )
        vectors: list[ChunkVector] = []
        seq_base = processed + 1
        for i, piece in enumerate(batch, start=seq_base):
            vectors.append(ChunkVector(
                chunk_id=chunk_id_of(state["doc_id"], state["version"], i, piece),
                doc_id=state["doc_id"], version=state["version"], domain=state["domain"],
                chapter=None, seq_no=i, content=piece,
                content_hash=hashlib.md5(piece.encode("utf-8")).hexdigest(),
                dense=[], sparse=sparse_from_text(piece),
            ))
        try:
            embedded = await run_sync(self._embedding.embed, batch, 0)
            for v, vec in zip(vectors, embedded):
                v.dense = vec
            await self._vector.upsert(ctx, vectors)  # A 槽同步写
            await run_sync(self._kb.save_chunk_vectors, vectors)
            await run_sync(self._kb.commit)
            asyncio.create_task(self._async_write_b(ctx, vectors))  # B 异步补写
            processed += len(batch)
            state["processed"] = processed
            state["status"] = "done" if processed >= len(pieces) else "running"
            state["message"] = f"已处理 {processed}/{len(pieces)} 个切片"
        except Exception as exc:
            state["errors"] = (state.get("errors", []) + [f"{type(exc).__name__}: {exc}"])[-5:]
            state["status"] = "failed"
            state["message"] = "处理失败，请查看错误"
        self._cache.save_task(task_id, state, self._TASK_TTL)
        return self._task_vo(state)

    async def ingest_poll(self, task_id: str) -> TaskVO:
        state = self._cache.get_task(task_id)
        if not state:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"task_id": task_id})
        return self._task_vo(state)

    async def ingest_cancel(self, task_id: str) -> TaskVO:
        state = self._cache.get_task(task_id)
        if not state:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"task_id": task_id})
        if state.get("status") not in ("done", "expired"):
            state["status"] = "expired"
            state["message"] = "任务已取消，未处理切片不再执行"
        self._cache.save_task(task_id, state, self._TASK_TTL)
        return self._task_vo(state)


__all__ = ["KbService", "TOP_K"]
