"""向量仓储与 Embedding 契约一致性（防止 await 同步函数/签名漂移回归）。"""
from __future__ import annotations

import inspect

import pytest

from app.contracts.protocols import IEmbeddingClient, IVectorRepository
from app.core.container import _index_ctx, _make_embedding, _make_vector
from app.services.kb import KbService


def test_vector_repo_methods_match_async_protocol():
    """Service 以 await 调用仓储：实现必须是 coroutine function。"""
    repo = _make_vector()
    for name in ("upsert", "hybrid_search", "delete_by_doc"):
        impl = getattr(repo, name)
        assert inspect.iscoroutinefunction(impl), f"{name} 必须是 async"
        proto = getattr(IVectorRepository, name)
        assert callable(proto)


def test_embedding_client_is_sync_protocol():
    """IEmbeddingClient.embed 为同步；Service 必须经 run_sync 适配。"""
    client = _make_embedding()
    proto_sig = inspect.signature(IEmbeddingClient.embed)
    impl_sig = inspect.signature(client.embed)
    # Protocol 方法签名含 self，绑定实现去掉 self 后比较
    assert list(impl_sig.parameters) == list(proto_sig.parameters)[1:]
    assert not inspect.iscoroutinefunction(client.embed)


def test_kb_service_uses_run_sync_not_await_on_embedding():
    """静态防护：kb.py 不得出现 `await self._embedding.embed`。"""
    from pathlib import Path
    src = Path(__file__).resolve().parents[2] / "app/services/kb.py"
    text = src.read_text(encoding="utf-8")
    assert "await self._embedding.embed(" not in text
    assert "run_sync(self._embedding.embed" in text


def test_collection_name_includes_dimension():
    from app.dao.repositories.vector import collection_name
    ctx = _index_ctx(1, "purchase")
    assert "_d256" in collection_name(ctx, 256)
    assert "_d1536" in collection_name(ctx, 1536)
    assert collection_name(ctx, 256) != collection_name(ctx, 1536)


def test_sparse_ids_are_stable():
    from app.dao.repositories.vector import sparse_ids
    a = sparse_ids({"采购": 2.0, "order": 1.0})
    b = sparse_ids({"order": 1.0, "采购": 2.0})
    assert a == b
    assert all(isinstance(k, int) for k in a)


@pytest.mark.integration
def test_milvus_hybrid_search_returns_citations():
    """真实 Milvus：种子向量已灌入时，检索须命中（需先跑 seed_kb_vectors.py）。"""
    import asyncio
    from app.contracts.dto import Principal
    from app.core.container import make_kb_repo
    from app.dao.database import get_sys_session_factory

    p = Principal(user_id=1, username="chenlx", role_codes=["R01"], perm_codes=[],
                  session_id="x", token_version=1, trace_id="t")
    session = get_sys_session_factory()()
    try:
        kb = KbService(
            make_kb_repo(session), _make_cache_or_skip(), _make_vector(),
            _make_embedding(), _make_llm_or_skip(), None,
        )
        cites = asyncio.run(kb.retrieve(p, "采购订单审批流程", _index_ctx(1, "purchase")))
        assert len(cites) > 0
        assert all(c.chunk_id and c.doc_id for c in cites)
    finally:
        session.close()


def _make_cache_or_skip():
    from app.core.container import _make_cache
    try:
        return _make_cache()
    except Exception:
        pytest.skip("Redis 不可用")


def _make_llm_or_skip():
    from app.core.container import _make_llm
    try:
        return _make_llm()
    except Exception:
        pytest.skip("LLM 不可用")
