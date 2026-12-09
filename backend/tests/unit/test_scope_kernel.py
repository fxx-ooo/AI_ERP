"""L2 数据权限内核单测：双重编码、旧键名兼容、全范围标记、谓词交集。"""
from __future__ import annotations

import json

from app.contracts.dto import DataScope
from app.core.scope_resolver import (
    _ALL_KEY, full_access_scope, is_full_access, normalize_scope_values,
)
from app.dao import l2_scope
from app.dao.models.inventory import ErpStock


def test_normalize_plain_dict():
    got = normalize_scope_values({"dept": ["D01"], "wh": ["W01"], "emp": ["E001"]})
    assert got == {"dept": ["D01"], "wh": ["W01"], "emp": ["E001"]}


def test_normalize_double_encoded_json():
    """seed_align 历史 bug：JSON 列被二次 dumps，PyMySQL 读回是带引号的字符串。"""
    raw = json.dumps(json.dumps({"dept": ["D03"], "employee": ["E003"], "warehouse": ["W02"]}))
    assert normalize_scope_values(raw) == {
        "dept": ["D03"], "wh": ["W02"], "emp": ["E003"]
    }


def test_normalize_alias_keys():
    got = normalize_scope_values({"warehouse": ["W01", "W02"], "employee": ["E001"]})
    assert got == {"wh": ["W01", "W02"], "emp": ["E001"]}


def test_normalize_dedups_and_drops_garbage():
    got = normalize_scope_values({"dept": ["D01", "D01", None], "evil": "x"})
    assert got == {"dept": ["D01"]}


def test_normalize_dirty_returns_none():
    assert normalize_scope_values("not-json") is None
    assert normalize_scope_values(json.dumps([1, 2, 3])) is None


def test_full_access_marker():
    scope = full_access_scope()
    assert is_full_access(scope)
    assert scope.scope_values == {_ALL_KEY: True}
    assert not is_full_access(DataScope(business_type="all"))
    # 外部伪造的单值字段不能冒充全范围
    assert not is_full_access(DataScope(business_type="all", scope_dept_code="D03"))


def test_has_any_scope_covers_marker_and_aliases():
    assert l2_scope.has_any_scope(full_access_scope())
    assert l2_scope.has_any_scope(DataScope(
        business_type="all", scope_values={"warehouse": ["W01"]}
    ))
    assert not l2_scope.has_any_scope(DataScope(business_type="all"))
    assert not l2_scope.has_any_scope(None)


def test_scope_predicate_full_access_is_true():
    from sqlalchemy import true
    sql = l2_scope.scope_predicate(ErpStock, full_access_scope())
    assert str(sql.compile(compile_kwargs={"literal_binds": True})) == str(
        true().compile(compile_kwargs={"literal_binds": True})
    )


def test_scope_predicate_merges_alias_values():
    scope = DataScope(
        business_type="all",
        scope_dept_code="D99",
        scope_values={
            "dept": ["D01", "D02"], "wh": ["W01"],
            "warehouse": ["W02"], "employee": ["E001"],
        },
    )
    sql = str(l2_scope.scope_predicate(ErpStock, scope).compile(
        compile_kwargs={"literal_binds": True}
    ))
    assert "'W01'" in sql and "'W02'" in sql and "'E001'" in sql
    assert "'D01'" in sql and "'D02'" in sql
    assert "D99" not in sql  # 同维度多值优先于单值


def test_scope_predicate_fails_closed_without_scope():
    from sqlalchemy import false
    sql = l2_scope.scope_predicate(ErpStock, None)
    assert str(sql.compile(compile_kwargs={"literal_binds": True})) == str(
        false().compile(compile_kwargs={"literal_binds": True})
    )
