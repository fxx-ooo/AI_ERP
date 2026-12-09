"""tool_name → ERP ORM 模型映射 + 可执行列白名单（T10 / 09 §9.3）。

- 22 只读 + 18 写工具通过 erp_table 找到 ORM 模型；模型从 models 包按表清单注册；
- L2 注入依赖模型带三维锚点（ScopeColumns），明细表通过主表 JOIN 继承（A2/E-02）；
- 列名白名单从 ORM __table__.columns 动态生成，杜绝前端字符串拼 SQL（U-05）。

本模块只在 dao 层内部使用，不进入契约层。
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import DeclarativeBase

from app.contracts.tool_catalog import TOOL_BY_NAME
from app.dao.models import (
    audit, finance, inventory, kb, misc, organization, production,
    purchase, quality_hr, rbac, sales, system, write,
)
from app.dao.models import __all__ as _model_modules

# 汇总两库所有声明模型：遍历各模块的 SysBase/ErpBase 子类。
_MODEL_BY_TABLE: dict[str, type[DeclarativeBase]] = {}
for _mod_name in _model_modules:
    _mod = globals()[_mod_name]
    for _attr in dir(_mod):
        _obj = getattr(_mod, _attr)
        if isinstance(_obj, type) and hasattr(_obj, "__tablename__"):
            _MODEL_BY_TABLE[_obj.__tablename__] = _obj


def model_for_table(table: str) -> type[DeclarativeBase] | None:
    return _MODEL_BY_TABLE.get(table)


def model_for_tool(tool_name: str) -> type[DeclarativeBase] | None:
    spec = TOOL_BY_NAME.get(tool_name)
    return model_for_table(spec.erp_table) if spec and spec.erp_table else None


def columns_of(model: type[DeclarativeBase]) -> frozenset[str]:
    return frozenset(model.__table__.columns.keys())


def has_scope(model: type[DeclarativeBase]) -> bool:
    return all(hasattr(model, c) for c in ("scope_dept_code", "scope_wh_code", "scope_emp_code"))


ALL_TABLES = frozenset(_MODEL_BY_TABLE)

__all__ = [
    "model_for_table", "model_for_tool", "columns_of", "has_scope", "ALL_TABLES",
]
