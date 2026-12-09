"""L2 强制数据权限注入（09 §5.4 / §6 / X-14/X-15/T-23）。

三维 {组织 scope_dept_code + 仓库 scope_wh_code + 业务员 scope_emp_code}：
- 维度间取交集；同维度多值（scope_values）取并集 IN；NULL 维度跳过（A3）；
- 值只来自后端 Principal→DataScope，绝不采信 LLM/前端（R-07）；
- 无范围且无业务条件 → fail-closed 返回空集（X-14），不报错、不泄漏库内是否有数据；
- 明细表无锚点 → 由 Gateway JOIN 主表继承过滤（A2/E-02），本模块拒绝直接放行数。

本模块产出 SQLAlchemy 布尔表达式（绑定参数），零字符串拼接。dao 层内部使用。
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import and_, false, true
from sqlalchemy.sql.elements import ColumnElement

from app.contracts.dto import DataScope

_SCOPE_ATTRS = ("scope_dept_code", "scope_wh_code", "scope_emp_code")
# scope_values 的键 → 模型列属性名（X-15 约定 {"dept":[],"wh":[],"emp":[]}）。
# warehouse/employee 是一期种子的旧键名，保留兼容（归一化内核也会转换，此处双保险）。
_VALUE_KEY_TO_ATTR = {
    "dept": "scope_dept_code",
    "wh": "scope_wh_code", "warehouse": "scope_wh_code",
    "emp": "scope_emp_code", "employee": "scope_emp_code",
}
_ALL_KEY = "__all__"


def is_full_access(scope: DataScope | None) -> bool:
    """后端标记的系统管理员全范围（只来自 DB 种子，不采信外部输入）。"""
    return bool(scope and scope.scope_values and scope.scope_values.get(_ALL_KEY) is True)


def _values_for_attr(sv: dict, attr: str) -> list[Any]:
    """收集同一维度所有别名键的值并去重（兼容 dept/wh/warehouse/emp/employee 混用）。"""
    collected: list[Any] = []
    for key, mapped in _VALUE_KEY_TO_ATTR.items():
        if mapped != attr:
            continue
        val = sv.get(key)
        if not val:
            continue
        collected.extend(val if isinstance(val, (list, tuple, set)) else [val])
    return list(dict.fromkeys(collected))


def has_any_scope(scope: DataScope | None) -> bool:
    """三维是否至少有一个限定值（含多值、全范围标记）。"""
    if scope is None:
        return False
    if is_full_access(scope):
        return True
    if any(getattr(scope, a, None) is not None for a in _SCOPE_ATTRS):
        return True
    sv = scope.scope_values or {}
    return any(_values_for_attr(sv, attr) for attr in _SCOPE_ATTRS)


def scope_predicate(model: type, scope: DataScope | None) -> ColumnElement[bool]:
    """构造三维取交集的 WHERE 谓词。

    - 模型无锚点 → 抛 ValueError（明细表须由 Gateway JOIN 主表，禁止静默放行）；
    - scope is None / combine_rule 非 intersect → fail-closed 恒假；
    - 单维单值 =、单维多值 IN、NULL 跳过。
    """
    if scope is None or scope.combine_rule != "intersect":
        return false()
    if not all(hasattr(model, a) for a in _SCOPE_ATTRS):
        raise ValueError(f"{model.__name__} 无三维锚点；明细表须 JOIN 主表继承过滤（A2）")

    # 系统管理员全范围：不加任何 L2 谓词（含 ERP 行上维度为 NULL 的记录）。
    if is_full_access(scope):
        return true()

    clauses: list[ColumnElement[bool]] = []
    sv = scope.scope_values or {}
    for attr in _SCOPE_ATTRS:
        col = getattr(model, attr)
        # X-15：多值优先；同维度别名键（wh/warehouse、emp/employee）合并取并集。
        values = _values_for_attr(sv, attr)
        if values:
            clauses.append(col.in_(values))
        elif (single := getattr(scope, attr, None)) is not None:
            clauses.append(col == single)  # 绑定参数
        # NULL 维度 → 不限制（A3）
    return and_(*clauses) if clauses else true()


def empty_or_scope(model: type, scope: DataScope | None, *, has_business_filter: bool) -> ColumnElement[bool]:
    """X-14：无范围 + 无业务条件 → 恒假（空集 + 审计由上层留痕）；否则注入范围。

    has_business_filter 由 Gateway 依据 ToolCall.params 是否含有效业务条件判定。
    """
    if not has_any_scope(scope) and not has_business_filter:
        return false()
    return scope_predicate(model, scope)


def scope_header_values(scope: DataScope | None) -> dict[str, str | None]:
    """生成 Gateway→erp-sim 内部可信 X-Scope-* 头（NULL 维度=None 表示不限制）。

    这些头只在内部通道出现，绝不进入对外接口/前端/LLM（08 M13 红线）。
    """
    if scope is None:
        return {"X-Scope-Dept": None, "X-Scope-Wh": None,
                "X-Scope-Emp": None, "X-Scope-All": None}
    if is_full_access(scope):
        # 全范围必须跨内部 HTTP 通道传递，否则 db/http 双网关结果不一致（M13-08）。
        return {"X-Scope-Dept": None, "X-Scope-Wh": None,
                "X-Scope-Emp": None, "X-Scope-All": "1"}
    return {
        "X-Scope-Dept": scope.scope_dept_code,
        "X-Scope-Wh": scope.scope_wh_code,
        "X-Scope-Emp": scope.scope_emp_code,
        "X-Scope-All": None,
    }


__all__ = [
    "has_any_scope", "is_full_access", "scope_predicate", "empty_or_scope",
    "scope_header_values",
]
