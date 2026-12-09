"""精排客户端（T7 · R-19 / X-12，IRerankClient 实现）。

一期 NoOpRerankClient：RRF 融合后原序返回前 top_k 条，不改变上下游契约（09 §7.4）。
RERANK_ENABLED=true 时由 core/container 换真实实现（新依赖须走 C3 核验门禁，不擅自引入）。
"""
from __future__ import annotations

from app.contracts.dto import Hit


class NoOpRerankClient:
    def rerank(self, query: str, hits: list[Hit], top_k: int) -> list[Hit]:
        return list(hits[:top_k])


def rrf_merge(ranked_lists: list[list[Hit]], k: int = 60) -> list[Hit]:
    """RRF 融合（09 §7.2）：score = Σ 1/(k + rank_i)，rank 从 1 起。

    同 chunk_id 跨列表合并分数；按融合分降序，稳定按 chunk_id 排序保证可复现（X-17）。
    """
    k = k or 60
    scores: dict[str, float] = {}
    by_id: dict[str, Hit] = {}
    for hits in ranked_lists:
        for rank, hit in enumerate(hits, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)
            by_id.setdefault(hit.chunk_id, hit)
    merged = []
    for cid, score in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0])):
        hit = by_id[cid]
        merged.append(hit.model_copy(update={"score": score}))
    return merged


__all__ = ["NoOpRerankClient", "rrf_merge"]
