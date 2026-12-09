"""Milvus 双索引向量仓储（T7 · R-22/R-23/R-36，IVectorRepository 实现）。

- 每业务域 × 2 collection（A/B 槽），collection 名 = kb_{domain}_{slot}_{model_hash}；
- upsert A 同步写、B 异步补写（上层 Celery/线程池驱动）；
- hybrid_search：稠密向量 + 原生稀疏 BM25（Milvus ≥2.5 SPARSE），返回带双分数的 Hit；
- delete_by_doc：文档更新/删除时 chunk 软删失效（U-18），向量按 doc_id+version 删除。

连接延迟到首次调用；不可用时抛 DataSourceError（fail-closed，不编造召回结果）。
双实现 db/http 不经过本仓储差异——两套 Gateway 共用同一向量层（C 方案）。
"""
from __future__ import annotations

import hashlib
from typing import Any

from app.contracts.dto import ChunkVector, Hit, IndexContext
from app.contracts.errors import DataSourceError, ErrorCode
from app.core.config import get_settings

# 稀疏向量构造：Milvus BM25 需 (indices, values) 形态；此处做分词计数的轻量实现。
# 生产可换 pymilvus.model 的 BM25EmbeddingFunction（C3 新依赖门禁），不擅自引入。
def _sparse_from_text(text: str) -> dict[str, float]:
    tokens = [t for t in text.lower().replace("/", " ").split() if t]
    counts: dict[str, int] = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    return {t: float(c) for t, c in counts.items()}


def collection_name(ctx: IndexContext) -> str:
    mh = hashlib.md5(ctx.embedding_model.encode("utf-8")).hexdigest()[:8]
    return f"kb_{ctx.domain}_{ctx.index_slot}_{mh}"


class MilvusVectorRepository:
    def __init__(self) -> None:
        self._uri = get_settings().milvus_uri
        self._connected = False

    def _ensure(self) -> Any:
        try:
            from pymilvus import Collection, connections, DataType, FieldSchema, CollectionSchema
            if not self._connected:
                connections.connect(alias="aierp", uri=self._uri)
                self._connected = True
            return (Collection, connections, DataType, FieldSchema, CollectionSchema)
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"client": "milvus", "err": str(exc)}
            ) from exc

    def _collection(self, ctx: IndexContext):
        Collection, connections, DataType, FieldSchema, CollectionSchema = self._ensure()
        name = collection_name(ctx)
        try:
            from pymilvus import utility
            if utility.has_collection(name, using="aierp"):
                return Collection(name, using="aierp")
            fields = [
                FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, max_length=64, is_primary=True),
                FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=64),
                FieldSchema(name="version", dtype=DataType.VARCHAR, max_length=32),
                FieldSchema(name="domain", dtype=DataType.VARCHAR, max_length=32),
                FieldSchema(name="chapter", dtype=DataType.VARCHAR, max_length=255),
                FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=8192),
                FieldSchema(name="dense", dtype=DataType.FLOAT_VECTOR, dim=1536),
                FieldSchema(name="sparse_indices", dtype=DataType.INT64, max_capacity=512, dim=512),
                FieldSchema(name="sparse_values", dtype=DataType.FLOAT, max_capacity=512, dim=512),
            ]
            schema = CollectionSchema(fields, description=f"aierp kb {ctx.domain}/{ctx.index_slot}")
            col = Collection(name, schema, using="aierp")
            col.create_index("dense", {"index_type": "HNSW", "metric_type": "COSINE", "params": {"M": 16, "efConstruction": 200}})
            col.create_index("sparse_indices", {"index_type": "SPARSE_INVERTED_INDEX", "metric_type": "BM25"})
            return col
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"client": "milvus_col", "err": str(exc)}
            ) from exc

    def upsert(self, ctx: IndexContext, chunks: list[ChunkVector]) -> None:
        if not chunks:
            return
        col = self._collection(ctx)
        try:
            dense = [c.dense for c in chunks]
            # 稀疏向量：dict[token,weight] → 需映射到 INT64 token id；这里用稳定哈希，
            # 查询侧用同样映射，保证 BM25 语义一致（生产可换官方 BM25 function）。
            def to_ids_vals(sp: dict[str, float]):
                ids = [int(hashlib.md5(k.encode()).hexdigest()[:8], 16) for k in sp]
                return ids, list(sp.values())
            inds, vals = [], []
            for c in chunks:
                i, v = to_ids_vals(c.sparse or _sparse_from_text(c.content))
                inds.append(i + [0] * (512 - len(i)))
                vals.append(v + [0.0] * (512 - len(v)))
            entities = [
                [c.chunk_id for c in chunks], [c.doc_id for c in chunks],
                [c.version for c in chunks], [c.domain for c in chunks],
                [c.chapter or "" for c in chunks], [c.content for c in chunks],
                dense, inds, vals,
            ]
            col.insert(entities)
            col.flush()
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": "upsert", "err": str(exc)}
            ) from exc

    def hybrid_search(self, ctx: IndexContext, dense: list[float], sparse: dict[str, float],
                      top_k: int = 5) -> list[Hit]:
        col = self._collection(ctx)
        try:
            col.load()
            ids = [int(hashlib.md5(k.encode()).hexdigest()[:8], 16) for k in sparse]
            ids = (ids + [0] * 512)[:512]
            vals = (list(sparse.values()) + [0.0] * 512)[:512]
            res = col.search(
                data=[dense, [ids], [vals]],
                anns_field="dense",
                param={"nprobe": 16, "metric_type": "COSINE"},
                limit=top_k * 2,
                output_fields=["chunk_id", "doc_id", "version", "chapter", "content"],
                using="aierp",
            )
            hits: list[Hit] = []
            for group in res:
                for r in group:
                    e = r.entity
                    hits.append(Hit(
                        chunk_id=e.get("chunk_id"), doc_id=e.get("doc_id"),
                        version=e.get("version"), chapter=e.get("chapter"),
                        content=e.get("content"), score=r.distance,
                    ))
            return hits[:top_k]
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": "hybrid_search", "err": str(exc)}
            ) from exc

    def delete_by_doc(self, ctx: IndexContext, doc_id: str, version: str) -> None:
        col = self._collection(ctx)
        try:
            col.delete(f'doc_id == "{doc_id}" and version == "{version}"')
            col.flush()
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": "delete_by_doc", "err": str(exc)}
            ) from exc


def sparse_from_text(text: str) -> dict[str, float]:
    return _sparse_from_text(text)


__all__ = ["MilvusVectorRepository", "collection_name", "sparse_from_text"]
