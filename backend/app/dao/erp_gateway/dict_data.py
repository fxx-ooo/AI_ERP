"""ERP 主数据字典构建器（M09-02~08 / M13-02）。

每个 builder(session, scope 可选) → list[dict]；从真实 erp_* 主数据表查询，
SQLAlchemy 绑定参数、默认过滤逻辑删、L2 范围（dict 场景一般全量返回，权限配置页用）。
"""
from __future__ import annotations

from typing import Any, Callable

from sqlalchemy import select

from app.dao.repositories.model_map import model_for_table


def _simple(table: str, columns: list[str]) -> Callable:
    def build(session, scope=None) -> list[dict]:
        model = model_for_table(table)
        if model is None:
            return []
        cols = [getattr(model, c) for c in columns if hasattr(model, c)]
        rows = session.execute(select(*cols).where(model.is_deleted == 0)).all()
        return [dict(zip([c for c in columns if hasattr(model, c)], r)) for r in rows]
    return build


DICT_BUILDERS: dict[str, Callable] = {
    "materials": _simple("erp_material", ["material_code", "material_name", "spec", "unit"]),
    "warehouses": _simple("erp_warehouse", ["warehouse_code", "warehouse_name"]),
    "suppliers": _simple("erp_supplier", ["supplier_code", "supplier_name"]),
    "customers": _simple("erp_customer", ["customer_code", "customer_name"]),
    "workshops": _simple("erp_workshop", ["workshop_code", "workshop_name"]),
    "departments": _simple("erp_department", ["dept_code", "dept_name"]),
    "employees": _simple("erp_employee", ["emp_code", "emp_name"]),
}

__all__ = ["DICT_BUILDERS"]
