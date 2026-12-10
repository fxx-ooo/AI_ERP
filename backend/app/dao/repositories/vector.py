"""Milvus 双索引向量仓储（T7 · 09 §7.2 / R-12/R-13）。

- 每业务域 A/B 双 collection：kb_{domain}_{slot}_{model_hash8}；
- schema：dense=FLOAT_VECTOR(1536) + sparse=SPARSE_FLOAT_VECTOR（BM25 风格权重）；
- 检索：dense + sparse 两路混合召回，RRFRanker(k=60) 融合；
- 查询侧与入库侧使用同一 md5(token)→INT64 映射，保证稀疏语义一致。

注意：RRF 精排仍在 contracts.rag.rrf_merge（无 IO，可单测）；此处是 Milvus
服务端混合召回的 RRF，与业务层 RRF 是不同层级（09 §7.2 / M13-08）。
"""
from __future__ import annotations

import asyncio
import hashlib

from app.contracts.dto import ChunkVector, Hit, IndexContext
from app.contracts.errors import DataSourceError, ErrorCode
from app.core.config import get_settings

_DENSE_DIM = 1536  # 默认（生产 Embedding）；离线 HashEmbeddingFallback 为 256，按实际动态建表
_SPARSE_MAX = 512


def collection_name(ctx: IndexContext, dim: int = _DENSE_DIM) -> str:
    mh = hashlib.md5(ctx.embedding_model.encode("utf-8")).hexdigest()[:8]
    return f"kb_{ctx.domain}_{ctx.index_slot}_{mh}_d{dim}"


def _sparse_from_text(text: str) -> dict[str, float]:
    tokens = [t for t in (text or "").lower().replace("/", " ").split() if t]
    counts: dict[str, int] = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    return {t: float(c) for t, c in counts.items()}


def sparse_ids(sparse: dict[str, float]) -> dict[int, float]:
    """token → 稳定 INT64 id（与入库/查询共用）。"""
    out: dict[int, float] = {}
    for key, weight in list((sparse or {}).items())[:_SPARSE_MAX]:
        out[int(hashlib.md5(key.encode("utf-8")).hexdigest()[:8], 16)] = float(weight)
    return out


class MilvusVectorRepository:
    def __init__(self) -> None:
        self._uri = get_settings().milvus_uri
        self._connected = False

    def _ensure(self) -> None:
        try:
            from pymilvus import connections
            if not self._connected:
                connections.connect(alias="aierp", uri=self._uri)
                self._connected = True
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"client": "milvus", "err": str(exc)}
            ) from exc

    def _client(self):
        self._ensure()
        from pymilvus import MilvusClient
        return MilvusClient(uri=self._uri)

    def _collection(self, ctx: IndexContext, dim: int = _DENSE_DIM):
        self._ensure()  # 必须先建连接，ORM 侧 utility/Collection 依赖 alias="aierp"
        from pymilvus import (
            Collection, DataType, FieldSchema, CollectionSchema, utility,
        )
        name = collection_name(ctx, dim)
        try:
            if utility.has_collection(name, using="aierp"):
                return Collection(name, using="aierp")
            fields = [
                FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, max_length=128, is_primary=True),
                FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=64),
                FieldSchema(name="version", dtype=DataType.VARCHAR, max_length=32),
                FieldSchema(name="domain", dtype=DataType.VARCHAR, max_length=32),
                FieldSchema(name="chapter", dtype=DataType.VARCHAR, max_length=255),
                FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=8192),
                FieldSchema(name="dense", dtype=DataType.FLOAT_VECTOR, dim=dim),
                FieldSchema(name="sparse", dtype=DataType.SPARSE_FLOAT_VECTOR),
            ]
            schema = CollectionSchema(fields, description=f"aierp kb {ctx.domain}/{ctx.index_slot}")
            col = Collection(name, schema, using="aierp")
            col.create_index("dense", {
                "index_type": "HNSW", "metric_type": "COSINE",
                "params": {"M": 16, "efConstruction": 200},
            })
            # token 权重已有本地 BM25 风格计数；Milvus 侧 sparse 字段不是
            # Function 输出，metric 只能用 IP（BM25 metric 仅限 Function output）。
            col.create_index("sparse", {
                "index_type": "SPARSE_INVERTED_INDEX", "metric_type": "IP",
                "params": {"drop_ratio_build": 0.2},
            })
            col.load()
            return col
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"client": "milvus_col", "err": str(exc)}
            ) from exc

    async def upsert(self, ctx: IndexContext, chunks: list[ChunkVector]) -> None:
        """async 契约：同步 Milvus IO 下沉线程池（IVectorRepository.upsert）。"""
        if not chunks:
            return
        await asyncio.to_thread(self._upsert_sync, ctx, chunks)

    def _upsert_sync(self, ctx: IndexContext, chunks: list[ChunkVector]) -> None:
        dim = len(chunks[0].dense or []) or _DENSE_DIM
        col = self._collection(ctx, dim)
        try:
            entities = [
                [c.chunk_id for c in chunks],
                [c.doc_id for c in chunks],
                [c.version or "V1.0" for c in chunks],
                [c.domain for c in chunks],
                [c.chapter or "" for c in chunks],
                [(c.content or "")[:8192] for c in chunks],
                [list(c.dense or [0.0] * dim) for c in chunks],
                [sparse_ids(c.sparse or _sparse_from_text(c.content)) for c in chunks],
            ]
            col.upsert(entities)
            col.flush()
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": "upsert", "err": str(exc)}
            ) from exc

    async def hybrid_search(
        self, ctx: IndexContext, dense: list[float], sparse: dict[str, float],
        top_k: int = 5,
    ) -> list[Hit]:
        """dense + sparse 双路召回 → Milvus 服务端 RRF(k=60) 融合。"""
        return await asyncio.to_thread(self._hybrid_search_sync, ctx, dense, sparse, top_k)

    def _hybrid_search_sync(
        self, ctx: IndexContext, dense: list[float], sparse: dict[str, float],
        top_k: int = 5,
    ) -> list[Hit]:
        from pymilvus import AnnSearchRequest, RRFRanker

        dim = len(dense or []) or _DENSE_DIM
        name = collection_name(ctx, dim)
        col = self._collection(ctx, dim)
        try:
            col.load()
            client = self._client()
            limit = max(1, min(top_k * 2, 64))
            dense_req = AnnSearchRequest(
                data=[list(dense or [0.0] * dim)],
                anns_field="dense",
                param={"metric_type": "COSINE", "params": {"ef": 64}},
                limit=limit,
            )
            sparse_req = AnnSearchRequest(
                data=[sparse_ids(sparse)],
                anns_field="sparse",
                param={"metric_type": "IP", "params": {"drop_ratio_search": 0.2}},
                limit=limit,
            )
            rows = client.hybrid_search(
                collection_name=name,
                reqs=[dense_req, sparse_req],
                ranker=RRFRanker(k=get_settings().rrf_k or 60),
                limit=top_k,
                output_fields=["chunk_id", "doc_id", "version", "chapter", "content"],
            )
            hits: list[Hit] = []
            for group in rows or []:
                for r in group:
                    entity = r.get("entity", {}) if isinstance(r, dict) else r.entity.__dict__
                    hits.append(Hit(
                        chunk_id=entity.get("chunk_id"), doc_id=entity.get("doc_id"),
                        version=entity.get("version"), chapter=entity.get("chapter"),
                        content=entity.get("content"), score=float(r.get("distance", 0.0)),
                    ))
            return hits[:top_k]
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": "hybrid_search", "err": str(exc)}
            ) from exc

    async def delete_by_doc(self, ctx: IndexContext, doc_id: str, version: str) -> None:
        await asyncio.to_thread(self._delete_by_doc_sync, ctx, doc_id, version)

    def _delete_by_doc_sync(self, ctx: IndexContext, doc_id: str, version: str) -> None:
        from pymilvus import utility
        self._ensure()
        try:
            # 维度后缀在 collection 名里，按存在的实际 collection 删（兼容 256/1536）。
            names = [n for n in utility.list_collections(using="aierp")
                     if n.startswith(collection_name(ctx).rsplit("_d", 1)[0] + "_d")]
            if not names:
                return
            for name in names:
                col = self._collection(ctx, int(name.rsplit("_d", 1)[-1]))
                col.delete(f'doc_id == "{doc_id}" and version == "{version}"')
                col.flush()
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": "delete_by_doc", "err": str(exc)}
            ) from exc


__all__ = ["MilvusVectorRepository", "collection_name", "sparse_ids"]
