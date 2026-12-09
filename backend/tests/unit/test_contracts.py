"""纯契约单测：chunk_id / RRF / 状态机 / L1 白名单 / 工具目录。"""
from __future__ import annotations

import pytest

from app.contracts.dto import Hit
from app.contracts.enums import WRITE_TERMINAL, WRITE_TRANSITIONS, WriteStatus
from app.contracts.rag import chunk_id_of, rrf_merge, semantic_chunks, sparse_from_text
from app.contracts.tool_catalog import (
    ALL_TOOLS, FORBIDDEN_PARAMS, READ_TOOLS, TOOL_BY_NAME, WRITE_TOOLS, param_schema,
)
from app.core.permission import has_function_permission, l1_validate


def hit(cid: str) -> Hit:
    return Hit(chunk_id=cid, doc_id=cid.split(":")[0], content=cid)


def test_chunk_id_is_stable_and_content_sensitive():
    a = chunk_id_of("D001", "V1", 3, "hello")
    assert a == chunk_id_of("D001", "V1", 3, "hello")
    assert a != chunk_id_of("D001", "V1", 4, "hello")
    assert a != chunk_id_of("D001", "V1", 3, "hello!")


def test_semantic_chunks_overlap():
    text = "甲" * 500 + "乙" * 500
    chunks = semantic_chunks(text, size=500, overlap=100)
    assert len(chunks) >= 2
    for first, second in zip(chunks, chunks[1:]):
        assert first[-100:] == second[:100]  # 相邻切片保留 100 字符重叠


def test_sparse_weights():
    assert sparse_from_text("采购 采购 / PO") == {"采购": 2.0, "po": 1.0}


def test_rrf_merges_and_sorts():
    merged = rrf_merge([[hit("a"), hit("b")], [hit("b"), hit("c")]], k=60)
    assert [h.chunk_id for h in merged][0] == "b"  # 出现在两路 → 分最高
    assert len(merged) == 3
    assert merged[0].score > merged[1].score


@pytest.mark.parametrize("frm,to", [
    (WriteStatus.PREVIEW, WriteStatus.EXECUTED),   # 不允许跳过确认
    (WriteStatus.EXECUTED, WriteStatus.CONFIRMED), # 终态回退
    (WriteStatus.EXPIRED, WriteStatus.CONFIRMED),
])
def test_forbidden_transitions(frm, to):
    assert to not in WRITE_TRANSITIONS[frm]


def test_terminal_states_have_no_outgoing():
    for state in WRITE_TERMINAL:
        assert WRITE_TRANSITIONS[state] == frozenset()


def test_happy_path_transitions():
    path = [WriteStatus.PREVIEW, WriteStatus.CONFIRMED, WriteStatus.PENDING_APPROVAL,
            WriteStatus.APPROVED, WriteStatus.EXECUTING, WriteStatus.EXECUTED,
            WriteStatus.REVERSED]
    for frm, to in zip(path, path[1:]):
        assert to in WRITE_TRANSITIONS[frm]


def test_tool_catalog_cardinality_and_names():
    assert (len(READ_TOOLS), len(WRITE_TOOLS), len(ALL_TOOLS)) == (22, 18, 40)
    assert len(TOOL_BY_NAME) == 40
    assert "query_inventory" in TOOL_BY_NAME
    assert "do_purchase_order" in TOOL_BY_NAME


def test_param_schema_is_json_serializable():
    import json
    for spec in ALL_TOOLS:
        schema = param_schema(spec)
        assert isinstance(schema, dict)
        json.dumps(schema, ensure_ascii=False)


def test_l1_drops_forbidden_params_and_flags():
    spec = TOOL_BY_NAME["query_inventory"]
    result = l1_validate(spec, {
        "page": 1,
        "scope_wh_code": "W99",
        "all_warehouse": "true",
        "is_admin": True,
        "garbage": "x",
    })
    assert result.clean_params == {"page": 1}
    assert set(result.dropped) == {"scope_wh_code", "all_warehouse", "is_admin", "garbage"}
    assert result.perm_attempt is True


def test_l1_does_not_flag_normal_params():
    spec = TOOL_BY_NAME["query_inventory"]
    result = l1_validate(spec, {"page": 1, "page_size": 20})
    assert result.perm_attempt is False
    assert result.dropped == []


def test_function_permission():
    assert has_function_permission(["tool.query.query_inventory"], "tool.query.query_inventory")
    assert not has_function_permission([], "tool.query.query_inventory")
    assert has_function_permission([], None)  # 无权限要求 → 放行
