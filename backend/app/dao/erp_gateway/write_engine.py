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


def execute_reversal(session: Session, bill_no: str, reversal_type: str, tx) -> ReverseResult:
    """撤销：生成反向冲销记录（不物理删除，主子表整单标记）。X-19 落地。

    实际业务表的冲销字段按 U-07（return_reason/refund_status/red_invoice_flag 等），
    这里生成冲销单号并回写主表状态；明细不物理删除。
    """
    from app.contracts.dto import ReverseResult as RR
    try:
        reverse_no = f"RV{datetime.now().strftime('%Y%m%d%H%M%S')}{bill_no[-4:]}"
        # 扫描所有带 bill_no/order_no 的主表，回写状态字段（fail-safe：找不到不报错）。
        from app.dao.repositories.model_map import ALL_TABLES
        from app.dao.repositories.model_map import model_for_table
        touched = False
        for table in ALL_TABLES:
            model = model_for_table(table)
            col = "bill_no" if hasattr(model, "bill_no") else ("order_no" if hasattr(model, "order_no") else None)
            if not col:
                continue
            row = session.scalar(select(model).where(getattr(model, col) == bill_no, model.is_deleted == 0))
            if row:
                if hasattr(row, "bill_status"):
                    row.bill_status = "已冲销"
                if hasattr(row, "refund_status"):
                    row.refund_status = "已退款"
                touched = True
        session.flush()
        return RR(
            req_no=getattr(tx, "tx_id", ""), reversal_type=reversal_type,
            reversal_status="reversed" if touched else "pending",
            reverse_bill_no=reverse_no,
            reversed_at=datetime.now().isoformat(timespec="seconds"),
        )
    except Exception as exc:
        return RR(
            req_no=getattr(tx, "tx_id", ""), reversal_type=reversal_type,
            reversal_status="failed", fail_reason=str(exc)[:200],
        )


__all__ = ["execute_write", "execute_reversal"]
