"""RAG / 索引切换 / 缓存键单测（纯计算 + 假仓储，不依赖 Milvus）。"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from app.contracts.errors import IndexGateError
from app.core.scope_resolver import full_access_scope
from app.dao.repositories.cache import RedisCacheRepository
from app.services.index import IndexService


def wm(domain: str, slot: str, *, allowed: int, pending: int, active: int):
    return SimpleNamespace(
        domain=domain, index_slot=slot, switch_allowed=allowed,
        pending_count=pending, is_active=active, last_switch_at=None,
        embedding_model="m", collection_name=f"kb_{domain}_{slot}",
    )


class FakeWatermarkRepo:
    def __init__(self, rows):
        self.rows = rows  # key: (domain, slot)

    def list_all(self):
        return list(self.rows.values())

    def get(self, domain, slot):
        return self.rows.get((domain, slot))

    def update(self, row):
        self.rows[(row.domain, row.index_slot)] = row


def test_query_and_chunk_cache_keys_are_slot_isolated():
    qa = RedisCacheRepository.query_key("A", "abc")
    qb = RedisCacheRepository.query_key("B", "abc")
    assert qa == "emb:A:abc"
    assert qb == "emb:B:abc"
    assert qa != qb
    assert RedisCacheRepository.chunk_key("A", "cid") == "emb:chunk:A:cid"


def test_index_switch_blocked_when_pending():
    rows = {
        ("purchase", "A"): wm("purchase", "A", allowed=1, pending=0, active=1),
        ("purchase", "B"): wm("purchase", "B", allowed=1, pending=3, active=0),
    }
    svc = IndexService(FakeWatermarkRepo(rows), None, None)
    with pytest.raises(IndexGateError):
        asyncio.run(svc.switch(SimpleNamespace(user_id=1), "B"))
    assert rows[("purchase", "A")].is_active == 1  # 门禁失败不得改状态


def test_index_switch_blocked_when_not_allowed():
    rows = {
        ("purchase", "A"): wm("purchase", "A", allowed=1, pending=0, active=1),
        ("purchase", "B"): wm("purchase", "B", allowed=0, pending=0, active=0),
    }
    svc = IndexService(FakeWatermarkRepo(rows), None, None)
    with pytest.raises(IndexGateError):
        asyncio.run(svc.switch(SimpleNamespace(user_id=1), "B"))


def test_index_switch_succeeds_when_gate_open():
    rows = {
        ("purchase", "A"): wm("purchase", "A", allowed=1, pending=0, active=1),
        ("purchase", "B"): wm("purchase", "B", allowed=1, pending=0, active=0),
    }
    svc = IndexService(FakeWatermarkRepo(rows), None, None)
    result = asyncio.run(svc.switch(SimpleNamespace(user_id=1), "B"))
    assert result.active_slot == "B"
    assert rows[("purchase", "A")].is_active == 0
    assert rows[("purchase", "B")].is_active == 1


def test_index_switch_rejects_unknown_slot():
    svc = IndexService(FakeWatermarkRepo({}), None, None)
    with pytest.raises(IndexGateError):
        asyncio.run(svc.switch(SimpleNamespace(user_id=1), "C"))


def test_full_access_scope_not_leaked_in_captcha_or_cache_keys():
    """全范围标记只存在 DB 种子，不进入任何缓存键（防止跨用户串缓存）。"""
    assert "__all__" not in RedisCacheRepository.query_key("A", "h")
    assert full_access_scope().scope_values == {"__all__": True}
