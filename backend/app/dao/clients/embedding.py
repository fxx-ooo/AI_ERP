"""Embedding 客户端（T7 · R-35 双模型 + X-06 配置化，IEmbeddingClient 实现）。

A/B 双实现由 core/container 依据 ACTIVE_INDEX_SLOT 单一开关选择：
- A 槽：云端 OpenAI 协议 Embedding（默认 text-embedding-3-small）；
- B 槽：本地备 Embedding（bge-m3，OpenAI 兼容端点）。
具体 URL/Key/型号全走 config，不编造（X-06）。
超时由 config.embedding_timeout 控制（U-17：10s）；失败抛 DataSourceError 不编造向量。
"""
from __future__ import annotations

from typing import Any

from openai import OpenAI

from app.contracts.errors import DataSourceError, ErrorCode
from app.core.config import get_settings


class EmbeddingClient:
    """OpenAI 协议兼容 Embedding；model 由构造参数注入（双槽各自一个实例）。"""

    def __init__(self, model: str, *, base_url: str | None = None, api_key: str | None = None,
                 timeout_ms: int = 10000) -> None:
        self.model = model
        self.timeout_ms = timeout_ms
        s = get_settings()
        self._client = OpenAI(
            base_url=base_url or s.embedding_base_url or None,
            api_key=api_key or s.embedding_api_key or "EMPTY",
            timeout=timeout_ms / 1000,
        )

    def embed(self, texts: list[str], timeout_ms: int = 0) -> list[list[float]]:
        if not texts:
            return []
        try:
            resp = self._client.embeddings.create(
                model=self.model, input=texts,
                timeout=(timeout_ms or self.timeout_ms) / 1000,
            )
            return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE,
                details={"client": "embedding", "model": self.model, "err": str(exc)},
            ) from exc

    def dim(self) -> int:
        vec = self.embed(["维度探测"])
        return len(vec[0]) if vec else 0


class HashEmbeddingFallback:
    """离线/无模型环境的确定性占位实现（仅开发与契约测试用，不编造业务数据）。

    生产由 container 依据配置选择真实 EmbeddingClient；本类不进业务召回主链路承诺准确率，
    仅供无外部模型时跑通管道与单测。关键词哈希映射到固定维度，语义无意义但确定可复现。
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, texts: list[str], timeout_ms: int = 0) -> list[list[float]]:
        import hashlib
        out: list[list[float]] = []
        for t in texts:
            vec = [0.0] * self.dim
            for tok in t.lower().split():
                h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
                vec[h % self.dim] += 1.0
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            out.append([v / norm for v in vec])
        return out


__all__ = ["EmbeddingClient", "HashEmbeddingFallback"]
