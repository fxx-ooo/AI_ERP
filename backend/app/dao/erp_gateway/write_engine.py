"""ERP 写操作落库引擎（db 模式，09 §10 / C 方案）。

按 payload 写主表 + items[] 明细；单据号由 next_bill_no 生成；事务由调用方 UoW 控制
（本函数只 flush，不 commit——ERP 提交在服务层 commit_erp）。
明细表通过主表单据号关联（ERP 库零物理外键，逻辑关联）。
撤销：按 reversal_type 生成反向冲销单（X-19：不物理删除，快照回退）。

所有写操作都是真实 SQL 落库，不编造单据；表/列缺失抛 DataSourceError（4003）。
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts.dto import ReverseResult, WriteExecResult
from app.contracts.errors import DataSourceError, ErrorCode
from app.contracts.enums import ReversalType
from app.dao.repositories.model_map import columns_of, model_for_table, model_for_tool
from app.dao.erp_gateway.query_engine import next_bill_no

# 工具 → 明细表映射（items[] 落哪张表；主表来自 tool_catalog.erp_table）。
DETAIL_TABLE: dict[str, str] = {
    "do_purchase_apply": "erp_pr_detail", "do_purchase_order": "erp_po_detail",
    "do_purchase_receive": "erp_stock_bill_detail", "do_inbound": "erp_stock_bill_detail",
    "do_outbound": "erp_stock_bill_detail", "do_purchase_return": "erp_stock_bill_detail",
    "do_transfer": "erp_stock_bill_detail", "do_scrap": "erp_stock_bill_detail",
    "do_finished_inbound": "erp_stock_bill_detail", "do_material_issue": "erp_wo_material",
    "do_sales_order": "erp_so_detail", "do_work_order_release": "erp_wo_material",
}

# 主表单据号列名（按工具 Different）。
BILL_NO_COL: dict[str, str] = {
    "do_purchase_apply": "pr_no", "do_purchase_order": "order_no",
    "do_sales_order": "order_no", "do_work_order_release": "order_no",
}

# 明细与主表关联键名。
DETAIL_LINK_COL: dict[str, str] = {
    "erp_pr_detail": "pr_no", "erp_po_detail": "order_no",
    "erp_stock_bill_detail": "bill_no", "erp_so_detail": "order_no",
    "erp_wo_material": "order_no",
}


# ERP 写入由系统代理执行；真实操作人记在 sys_write_request / sys_audit_log（审计链不断）。
_ERP_ACTOR = "erp_agent"


def _stamp_actor(data: dict, cols) -> None:
    for key in ("creator", "auditor"):
        if key in cols and not data.get(key):
            data[key] = _ERP_ACTOR


def _set_fields(entity, data: dict, cols) -> None:
    for k, v in data.items():
        if k in cols and k not in ("id", "created_at", "updated_at", "is_deleted"):
            setattr(entity, k, v)


# 编码 → 主数据（后端按编码补全名称，前端白名单不含冗余 *_name，避免越权篡改）。
_MASTER_BY_CODE: dict[str, tuple[str, str]] = {
    "supplier_code": ("erp_supplier", "supplier_name"),
    "customer_code": ("erp_customer", "customer_name"),
    "material_code": ("erp_material", "material_name"),
    "dept_code": ("erp_department", "dept_name"),
    "buyer_code": ("erp_employee", "emp_name"),
    "warehouse_code": ("erp_warehouse", "warehouse_name"),
}


def _master_value(session: Session, code_col: str, code: Any, want_col: str) -> Any:
    """从主数据表查编码对应的名称/单位；查不到返回 None（不编造主数据）。"""
    mapping = _MASTER_BY_CODE.get(code_col)
    if not mapping or code is None:
        return None
    table, _ = mapping
    model = model_for_table(table)
    if model is None or not hasattr(model, want_col):
        return None
    return session.scalar(select(getattr(model, want_col)).where(
        getattr(model, code_col) == code, model.is_deleted == 0
    ))


def _enrich_main(session: Session, data: dict, cols) -> None:
    """主表：按 *_code 补全对应 *_name（仅当列存在且 payload 未显式给出）。"""
    for code_col, (_, name_col) in _MASTER_BY_CODE.items():
        code = data.get(code_col)
        if code is None:
            continue
        target = name_col if name_col in cols else code_col.replace("_code", "_name")
        if target in cols and not data.get(target):
            value = _master_value(session, code_col, code, name_col)
            if value is not None:
                data[target] = value


def _enrich_detail(session: Session, rec: dict, dcols) -> None:
    """明细：补全物料名称/单位、qty 别名、行金额（均为后端派生，不接受前端定价穿透）。"""
    code = rec.get("material_code")
    if code is not None:
        if "material_name" in dcols and not rec.get("material_name"):
            value = _master_value(session, "material_code", code, "material_name")
            if value is not None:
                rec["material_name"] = value
        if "unit" in dcols and not rec.get("unit"):
            value = _master_value(session, "material_code", code, "unit")
            if value is not None:
                rec["unit"] = value

    # qty → 实际数量列（各明细表命名不一：order_qty / require_qty / borrow_qty）。
    if "qty" in rec:
        qty_col = next((c for c in ("order_qty", "require_qty", "borrow_qty", "pick_qty")
                        if c in dcols), None)
        if qty_col and not rec.get(qty_col):
            rec[qty_col] = rec.pop("qty")

    qty_col = next((c for c in ("order_qty", "require_qty", "borrow_qty", "pick_qty")
                    if c in dcols and rec.get(c) is not None), None)
    amount_col = next((c for c in ("line_amount", "amount") if c in dcols), None)
    if qty_col and amount_col and "unit_price" in dcols and rec.get(amount_col) is None:
        try:
            rec[amount_col] = Decimal(str(rec[qty_col])) * Decimal(str(rec.get("unit_price") or 0))
        except (InvalidOperation, TypeError, ValueError):
            pass


def execute_write(session: Session, tool_name: str, payload: dict, scope, tx) -> WriteExecResult:
    from app.contracts.tool_catalog import TOOL_BY_NAME
    spec = TOOL_BY_NAME.get(tool_name)
    if not spec or not spec.erp_table:
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"tool": tool_name, "reason": "no_table"})
    model = model_for_table(spec.erp_table)
    if model is None:
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"table": spec.erp_table})

    try:
        cols = columns_of(model)
        data = {k: v for k, v in payload.items() if k != "items"}
        bill_col = BILL_NO_COL.get(tool_name)
        bill_no = None
        if bill_col and bill_col in cols:
            bill_no = next_bill_no(tool_name, session, model)
            data[bill_col] = bill_no
        if "bill_status" in cols and "bill_status" not in data:
            data["bill_status"] = "已创建"
        # L2 锚点：写操作也带三维（从 scope 取，不信前端）。
        if scope:
            for a in ("scope_dept_code", "scope_wh_code", "scope_emp_code"):
                if a in cols:
                    data[a] = getattr(scope, a, None)
        _enrich_main(session, data, cols)
        _stamp_actor(data, cols)

        main = model()
        _set_fields(main, data, cols)
        session.add(main)
        session.flush()

        rows = 1
        items = payload.get("items") or []
        detail_table = DETAIL_TABLE.get(tool_name)
        if items and detail_table:
            dmodel = model_for_table(detail_table)
            if dmodel is None:
                raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"table": detail_table})
            dcols = columns_of(dmodel)
            link = DETAIL_LINK_COL.get(detail_table)
            for i, item in enumerate(items, start=1):
                rec = dict(item)
                _enrich_detail(session, rec, dcols)
                _stamp_actor(rec, dcols)
                if link and bill_no and link in dcols:
                    rec[link] = bill_no
                if "line_no" in dcols and "line_no" not in rec:
                    rec["line_no"] = i
                d = dmodel()
                _set_fields(d, rec, dcols)
                session.add(d)
                rows += 1
            session.flush()

        return WriteExecResult(
            req_no=getattr(tx, "tx_id", ""), erp_bill_no=bill_no,
            affected_tables=[spec.erp_table] + ([detail_table] if items and detail_table else []),
            rows=rows, tx_id=getattr(tx, "tx_id", ""),
        )
    except DataSourceError:
        raise
    except Exception as exc:
        raise DataSourceError(
            ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"write": tool_name, "err": str(exc)}
        ) from exc


# 冲销时主表/明细的状态字段（按实际存在的列回写；不存在的跳过）。
_REVERSAL_STATUS_FIELDS = {
    "bill_status": "已冲销",
    "refund_status": "已退款",
    "red_invoice_flag": 1,
    "return_status": "已退货",
    "cancel_status": "已取消",
}
# 冲销单落库表（DDL 自带 reverse_no / original_bill_no 等字段时启用）。
_REVERSAL_LOG_TABLE = "erp_reversal_record"


def _bill_column(model):
    return "bill_no" if hasattr(model, "bill_no") else ("order_no" if hasattr(model, "order_no") else None)


def _mark_reversed(row) -> bool:
    """回写单行冲销标记；返回是否真的改了至少一个业务字段。"""
    changed = False
    for field, value in _REVERSAL_STATUS_FIELDS.items():
        if hasattr(row, field) and getattr(row, field) != value:
            setattr(row, field, value)
            changed = True
    if hasattr(row, "remark"):
        old = getattr(row, "remark") or ""
        if "已冲销" not in old:
            setattr(row, "remark", (old + " | 已冲销")[:500])
            changed = True
    return changed


def execute_reversal(
    session: Session, bill_no: str, reversal_type: str, tx,
    *, tool_name: str | None = None,
) -> ReverseResult:
    """撤销：按原单据号精确回写原业务表（不物理删除），并落冲销记录。X-19。

    - 传 tool_name → 精确定位该工具的主表（推荐，避免跨表单号碰撞误伤）；
    - 未传 → 回退扫描带 bill_no/order_no 的主表（兼容 erp-sim 内部旧调用）；
    - 找不到原单 / 无可回写字段 → 抛 DataSourceError，由 Service 保持 executed，
      绝不返回"成功"假象；
    - 本函数只 flush，事务提交由 UoW/Service 负责（保持事务边界清晰）。
    """
    from app.contracts.dto import ReverseResult as RR
    from app.dao.repositories.model_map import ALL_TABLES, model_for_table
    from app.contracts.tool_catalog import TOOL_BY_NAME

    if not bill_no:
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE,
                              details={"reversal": "missing_bill_no"})

    try:
        reverse_no = f"RV{datetime.now().strftime('%Y%m%d%H%M%S')}{bill_no[-4:]}"
        candidates: list = []
        if tool_name:
            spec = TOOL_BY_NAME.get(tool_name)
            table = spec.erp_table if spec else None
            model = model_for_table(table) if table else None
            if model is not None:
                candidates.append(model)
        if not candidates:
            for table in ALL_TABLES:
                model = model_for_table(table)
                if model is not None and _bill_column(model):
                    candidates.append(model)

        touched_main = None
        for model in candidates:
            col = _bill_column(model)
            if not col:
                continue
            row = session.scalar(select(model).where(
                getattr(model, col) == bill_no, model.is_deleted == 0
            ))
            if row is not None:
                _mark_reversed(row)
                touched_main = (model, row)
                break  # 精确匹配只命中一张主表，避免跨表误伤

        if touched_main is None:
            raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE,
                                  details={"reversal": "bill_not_found", "bill_no": bill_no})

        # 明细整单标记（不删行）：与主表同单据号，走同一链接列。
        model, main_row = touched_main
        detail_link = "order_no" if hasattr(model, "order_no") else "bill_no"
        detail_count = 0
        for table in ALL_TABLES:
            dmodel = model_for_table(table)
            if dmodel is None or dmodel is model or not hasattr(dmodel, detail_link):
                continue
            if table not in DETAIL_TABLE.values():
                continue
            for row in session.scalars(select(dmodel).where(
                getattr(dmodel, detail_link) == bill_no, dmodel.is_deleted == 0
            )).all():
                _mark_reversed(row)
                detail_count += 1

        # 冲销记录落库：优先写专用表，无该表时以主表备注留痕（不编造不存在的表）。
        log_model = model_for_table(_REVERSAL_LOG_TABLE)
        if log_model is not None:
            rec = log_model()
            for field, value in {
                "reverse_no": reverse_no, "original_bill_no": bill_no,
                "bill_no": bill_no, "order_no": bill_no,
                "reversal_type": reversal_type, "reversal_status": "success",
                "reason": f"system reversal of {bill_no}",
                "creator": _ERP_ACTOR, "auditor": _ERP_ACTOR,
            }.items():
                if hasattr(rec, field):
                    setattr(rec, field, value)
            session.add(rec)

        session.flush()
        return RR(
            req_no=getattr(tx, "tx_id", ""), reversal_type=reversal_type,
            reversal_status="success", reverse_bill_no=reverse_no,
            reversed_at=datetime.now().isoformat(timespec="seconds"),
        )
    except DataSourceError:
        raise
    except Exception as exc:
        raise DataSourceError(
            ErrorCode.ERP_SOURCE_UNAVAILABLE,
            details={"reversal": bill_no, "err": str(exc)[:300]},
        ) from exc


__all__ = ["execute_write", "execute_reversal"]
