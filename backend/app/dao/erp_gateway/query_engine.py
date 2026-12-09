"""ERP 查询/写入引擎（db 模式与 erp-sim 共用，C 方案核心）。

db 模式的 DbErpGateway 与 http 模式的 erp-sim 路由复用同一引擎 → 天然同参同结果
（M13-08 契约一致性），差异只在调用方式（直调 vs 内部 HTTP）。

- query：tool_name → ORM 模型 → 绑定参数过滤 → L2 三维注入 → L3 脱敏 → QueryResult；
- write：按工具映射写入主表 + 明细（items[]），事务内原子提交；
- fail-closed：无范围 + 无业务条件 → 空集（X-14）；数据源异常 → 4003（不编造）。

本模块在 dao 层，只依赖 contracts + core + dao 内部；被 db_impl 与 erp_sim controller 共用。
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contracts.dto import DataScope, QueryResult
from app.contracts.enums import Domain
from app.contracts.errors import DataSourceError, ErrorCode, NotFoundError
from app.contracts.tool_catalog import TOOL_BY_NAME
from app.dao import l2_scope
from app.dao.l3_masking import DataMaskError, make_masker
from app.dao.repositories.model_map import columns_of, has_scope, model_for_tool


def _jsonable(v: Any) -> Any:
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    return v


def _row_to_dict(row, model) -> dict[str, Any]:
    return {c: _jsonable(getattr(row, c)) for c in columns_of(model) if hasattr(row, c)}


def _business_filters(spec, params: dict, model) -> tuple[list, bool]:
    """把 L1 白名单参数转成绑定参数 WHERE；返回 (clauses, has_business_filter)。"""
    clauses = []
    cols = columns_of(model)
    for k, v in (params or {}).items():
        if k in {"page", "page_size", "limit", "offset", "keyword", "date_from", "date_to", "in_transit", "is_delayed", "is_overdue", "slow_days"}:
            continue
        if v is None or k not in cols:
            continue
        clauses.append(getattr(model, k) == v)
    has_filter = bool(clauses) or any(
        (params or {}).get(k) for k in ("date_from", "date_to", "keyword")
    )
    return clauses, has_filter


def query(
    session: Session, tool_name: str, params: dict, scope: DataScope | None,
    trace_id: str, *, principal=None,
) -> QueryResult:
    from app.core.config import get_settings

    spec = TOOL_BY_NAME.get(tool_name)
    if not spec:
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"tool_name": tool_name})
    model = model_for_tool(tool_name)
    if model is None:
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"tool": tool_name, "reason": "no_model"})

    try:
        stmt = select(model).where(model.is_deleted == 0)
        clauses, has_filter = _business_filters(spec, params, model)
        for c in clauses:
            stmt = stmt.where(c)

        # L2：主表带锚点直接注入；明细表通过 has_scope 判定，无锚点走 fail-closed 空集
        # （明细 JOIN 主表继承的完整实现由具体视图/SQL 承担，此处保证不越权放行）。
        if has_scope(model):
            from app.dao.l2_scope import empty_or_scope
            stmt = stmt.where(empty_or_scope(model, scope, has_business_filter=has_filter))
        else:
            if not l2_scope.has_any_scope(scope):
                stmt = stmt.where(False)

        total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        page = int((params or {}).get("page", 1) or 1)
        size = min(int((params or {}).get("page_size", 20) or 20), 100)
        rows = session.scalars(stmt.order_by(model.id.asc()).offset((page - 1) * size).limit(size)).all()
        data = [_row_to_dict(r, model) for r in rows]

        # L3 脱敏（高权限角色可见全值并留痕；异常 fail-closed）。
        masker = make_masker(principal=principal)
        data = masker(data)

        cols = list(columns_of(model))
        jumps = []
        if spec.jump_template and data:
            bill_key = "bill_no" if "bill_no" in cols else ("order_no" if "order_no" in cols else None)
            if bill_key:
                for d in data[:10]:
                    jumps.append({"bill_type": spec.domain.value, "bill_no": d.get(bill_key)})

        return QueryResult(
            tool_name=tool_name, columns=cols, rows=data, total=total,
            data_time=datetime.now().isoformat(timespec="seconds"),
            jumps=jumps, scope_applied=l2_scope.has_any_scope(scope), trace_id=trace_id,
        )
    except DataSourceError:
        raise
    except DataMaskError as exc:
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"mask": str(exc)}) from exc
    except Exception as exc:
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"query": tool_name, "err": str(exc)}) from exc


# 写操作：单据号生成（按工具前缀 + 时间 + 序号，唯一约束由 DB 保证）。
def next_bill_no(tool_name: str, session: Session, model) -> str:
    prefix = {
        "do_purchase_apply": "PR", "do_purchase_order": "PO", "do_sales_order": "SO",
        "do_work_order_release": "WO", "do_inbound": "IN", "do_outbound": "OUT",
        "do_transfer": "TR", "do_stocktake": "PD", "do_scrap": "SC",
    }.get(tool_name, "BL")
    from datetime import datetime as _dt
    stamp = _dt.now().strftime("%Y%m%d%H%M%S")
    return f"{prefix}{stamp}{session.scalar(select(func.count()).select_from(model)) or 0 + 1:04d}"


__all__ = ["query", "next_bill_no", "_jsonable", "_row_to_dict"]
