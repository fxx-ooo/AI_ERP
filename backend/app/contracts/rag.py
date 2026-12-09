"""RAG 纯计算工具（无外部依赖、无 IO：contracts 层，可被任意层引用）。

- 语义切片、chunk_id、稀疏 BM25 构造、RRF 融合都是纯函数（09 §4「纯计算工具除外」）；
- 放在 contracts 而非 dao/clients，避免 Service 为调用纯函数而 import dao（dep_check 铁律）。
"""
from __future__ import annotations

import hashlib

from app.contracts.dto import Hit

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100


def chunk_id_of(doc_id: str, version: str, seq_no: int, content: str) -> str:
    """X-03/T-39：chunk_id = doc_id + seq_no + 内容 hash（跨文档去重）。"""
    h = hashlib.md5(content.encode("utf-8")).hexdigest()[:16]
    return f"{doc_id}:{version}:{seq_no:05d}:{h}"


def semantic_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """按字符近似 token 切分（500/100，最小 100）。生产可换 tiktoken。"""
    if not text:
        return []
    out, start, n = [], 0, len(text)
    while start < n:
        end = min(start + size, n)
        piece = text[start:end].strip()
        if piece and len(piece) >= 100:
            out.append(piece)
        if end >= n:
            break
        start = end - overlap
    return out


def sparse_from_text(text: str) -> dict[str, float]:
    """轻量中文/英文分词计数 → 稀疏 BM25 权重（生产可换官方 BM25 function）。"""
    tokens = [t for t in text.lower().replace("/", " ").split() if t]
    counts: dict[str, int] = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    return {t: float(c) for t, c in counts.items()}


def rrf_merge(ranked_lists: list[list[Hit]], k: int = 60) -> list[Hit]:
    """RRF（09 §7.2）：score = Σ 1/(k+rank_i)，rank 从 1 起；同 chunk_id 合并分数。"""
    k = k or 60
    scores: dict[str, float] = {}
    by_id: dict[str, Hit] = {}
    for hits in ranked_lists:
        for rank, hit in enumerate(hits, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)
            by_id.setdefault(hit.chunk_id, hit)
    return [
        by_id[cid].model_copy(update={"score": score})
        for cid, score in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


__all__ = ["chunk_id_of", "semantic_chunks", "sparse_from_text", "rrf_merge", "CHUNK_SIZE", "CHUNK_OVERLAP"]
