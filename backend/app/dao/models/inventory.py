"""ERP 库 ORM 模型（T3 · 库存域）：11 张 erp_* 表。

由 backend/scripts/gen_erp_models.py 从 database/02_schema_erp.sql 自动生成，勿手工修改。
列定义 / 索引 / 唯一约束逐字对齐 DDL；六通用字段走 AuditColumns mixin、三维锚点走 ScopeColumns mixin。
零物理外键；同步 Session + pymysql（R-30 受控变更）。
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT, DECIMAL
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, ScopeColumns, ErpBase

class ErpStockBillMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_stock_bill_main — 库存单据主表。"""

    __tablename__ = "erp_stock_bill_main"
    __table_args__ = (
        UniqueConstraint("bill_no", name="uk_bill_no"),
        Index("idx_warehouse", "warehouse_code"),
        Index("idx_type", "bill_type"),
        Index("idx_related", "related_bill_no"),
        Index("idx_status", "bill_status"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "库存单据主表"},
    )

    bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="单据号")
    bill_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="单据类型：采购入库/生产入库/领料出库/销售出库/其他入库/其他出库")
    direction: Mapped[str] = mapped_column(String(8), nullable=False, comment="出入方向：in入库 out出库")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码（业务字段）")
    dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="部门编码（业务字段）")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    related_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="关联单据号（采购单/工单号/销售单）")
    total_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="单据总数量", server_default="0.0000")
    total_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="单据总金额", server_default="0.0000")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="单据状态：已创建/已审核/已关闭", server_default="已创建")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    sign_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="签收状态：待签收/已签收/拒收 [v1.2 新增]")
    sign_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="签收时间 [v1.2 新增]")
    sign_by: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="签收人 [v1.2 新增]")
    return_reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="退货原因 [v1.2 新增]")
    red_invoice_flag: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="红字发票标记：1是 0否 [v1.2 新增]", server_default="0")
    refund_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="退款状态：未退款/部分退款/已退款 [v1.2 新增]")


class ErpStockBillDetail(AuditColumns, ErpBase):
    """erp_stock_bill_detail — 库存单据明细表。"""

    __tablename__ = "erp_stock_bill_detail"
    __table_args__ = (
        UniqueConstraint("bill_no", "line_no", name="uk_bill_line"),
        Index("idx_bill", "bill_no"),
        Index("idx_material", "material_code"),
        Index("idx_batch", "batch_no"),
        {"comment": "库存单据明细表"},
    )

    bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="单据号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="出入库数量")
    unit_price: Mapped[Decimal | None] = mapped_column(DECIMAL(12,4), nullable=True, comment="单位成本", server_default="0.0000")
    line_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="行金额", server_default="0.0000")
    batch_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="批次号（批次管理物料必填）")
    produce_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="生产日期")
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="有效期至")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpStock(AuditColumns, ScopeColumns, ErpBase):
    """erp_stock — 库存余额台账表（现存量/呆滞料查询主表）。"""

    __tablename__ = "erp_stock"
    __table_args__ = (
        UniqueConstraint("material_code", "warehouse_code", name="uk_mat_wh"),
        Index("idx_last_out_date", "last_out_date"),
        Index("idx_warehouse", "warehouse_code"),
        Index("idx_material", "material_code"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "库存余额台账表（现存量/呆滞料查询主表）"},
    )

    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码（业务字段）")
    stock_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="账面库存数量", server_default="0.0000")
    locked_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="锁定数量", server_default="0.0000")
    occupy_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="销售占用数量", server_default="0.0000")
    available_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="可用数量 = 账面 - 锁定 - 销售占用", server_default="0.0000")
    unit_cost: Mapped[Decimal | None] = mapped_column(DECIMAL(12,4), nullable=True, comment="结存单位成本", server_default="0.0000")
    stock_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="库存金额", server_default="0.0000")
    last_in_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="最近入库日期")
    last_out_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="最近出库日期")


class ErpStockBatch(AuditColumns, ScopeColumns, ErpBase):
    """erp_stock_batch — 库存批次台账表（批次追溯/效期预警）。"""

    __tablename__ = "erp_stock_batch"
    __table_args__ = (
        UniqueConstraint("batch_no", "material_code", "warehouse_code", name="uk_batch_mat_wh"),
        Index("idx_mat_wh", "material_code", "warehouse_code"),
        Index("idx_expire", "expire_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "库存批次台账表（批次追溯/效期预警）"},
    )

    batch_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="批次号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码")
    source_bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="来源入库单号")
    in_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="入库总数量")
    remain_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="剩余可用数量")
    unit_cost: Mapped[Decimal] = mapped_column(DECIMAL(16,6), nullable=False, comment="入库单位成本")
    remain_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,6), nullable=False, comment="剩余库存金额")
    in_date: Mapped[date] = mapped_column(Date, nullable=False, comment="入库日期")
    produce_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="生产日期")
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="有效期至（效期管理物料）")
    supplier_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="供应商编码（采购入库批次）")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1可用 0已用完", server_default="1")


class ErpInventoryLedger(AuditColumns, ScopeColumns, ErpBase):
    """erp_inventory_ledger — 存货明细账（成本台账）。"""

    __tablename__ = "erp_inventory_ledger"
    __table_args__ = (
        UniqueConstraint("ledger_no", name="uk_ledger_no"),
        Index("idx_material_wh", "material_code", "warehouse_code"),
        Index("idx_bill", "bill_no"),
        Index("idx_book_time", "bookkeeping_time"),
        Index("idx_batch", "batch_no"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "存货明细账（成本台账）"},
    )

    ledger_no: Mapped[str] = mapped_column(String(64), nullable=False, comment="流水号")
    bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="关联单据号")
    bill_line_no: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="关联单据行号")
    bill_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="单据类型")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码")
    batch_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="批次号")
    direction: Mapped[str] = mapped_column(String(8), nullable=False, comment="出入方向：in入库 out出库")
    qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="出入库数量")
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(16,6), nullable=False, comment="单位成本")
    amount: Mapped[Decimal] = mapped_column(DECIMAL(18,6), nullable=False, comment="出入库金额")
    balance_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="结存数量")
    balance_price: Mapped[Decimal] = mapped_column(DECIMAL(16,6), nullable=False, comment="结存单价")
    balance_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,6), nullable=False, comment="结存金额")
    bookkeeping_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="记账时间", server_default=func.now())
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpMaterialBorrow(AuditColumns, ScopeColumns, ErpBase):
    """erp_material_borrow — 物料借用单。"""

    __tablename__ = "erp_material_borrow"
    __table_args__ = (
        UniqueConstraint("borrow_no", name="uk_borrow_no"),
        Index("idx_borrower", "borrower"),
        Index("idx_status", "bill_status"),
        Index("idx_return_date", "plan_return_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "物料借用单"},
    )

    borrow_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="借用单号")
    borrow_dept: Mapped[str] = mapped_column(String(32), nullable=False, comment="借用部门")
    borrower: Mapped[str] = mapped_column(String(32), nullable=False, comment="借用人")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    borrow_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="借用数量")
    return_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已归还数量", server_default="0.0000")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="借出仓库")
    borrow_date: Mapped[date] = mapped_column(Date, nullable=False, comment="借用日期")
    plan_return_date: Mapped[date] = mapped_column(Date, nullable=False, comment="计划归还日期")
    actual_return_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际归还日期")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="状态：已借出/部分归还/全部归还/已逾期", server_default="已借出")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpVmiConsume(AuditColumns, ScopeColumns, ErpBase):
    """erp_vmi_consume — VMI库存消耗结算表。"""

    __tablename__ = "erp_vmi_consume"
    __table_args__ = (
        UniqueConstraint("consume_no", name="uk_consume_no"),
        Index("idx_supplier", "supplier_code"),
        Index("idx_status", "settle_status"),
        Index("idx_consume_date", "consume_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "VMI库存消耗结算表"},
    )

    consume_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="消耗单号")
    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="供应商编码")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="VMI仓库编码")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    consume_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="消耗数量")
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(12,4), nullable=False, comment="结算单价")
    total_amount: Mapped[Decimal] = mapped_column(DECIMAL(16,4), nullable=False, comment="结算金额")
    consume_date: Mapped[date] = mapped_column(Date, nullable=False, comment="消耗日期")
    related_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="关联领用单据号")
    settle_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="结算状态：未结算/已对账/已开票/已付款", server_default="未结算")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpMaterialWhParam(AuditColumns, ScopeColumns, ErpBase):
    """erp_material_wh_param — 物料仓库库存参数表（预警配置；呆滞/缺货/超储/效期阈值）。"""

    __tablename__ = "erp_material_wh_param"
    __table_args__ = (
        UniqueConstraint("material_code", "warehouse_code", name="uk_mat_wh"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "物料仓库库存参数表（预警配置；呆滞/缺货/超储/效期阈值）"},
    )

    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码")
    safety_stock: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="安全库存", server_default="0.0000")
    min_stock: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="最低库存（低于触发缺货预警）", server_default="0.0000")
    max_stock: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="最高库存（高于触发超储预警）", server_default="0.0000")
    slow_days: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="呆滞天数阈值（演示脚本 90 天）", server_default="90")
    expire_warn_days: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="效期预警天数（到期前N天预警）", server_default="30")
    is_enable_alert: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否启用预警：1是 0否", server_default="1")
    owner_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="物料负责人（仓管员/计划员）")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpStockAlert(AuditColumns, ScopeColumns, ErpBase):
    """erp_stock_alert — 库存预警记录表（AI 风险分析核心数据源）。"""

    __tablename__ = "erp_stock_alert"
    __table_args__ = (
        UniqueConstraint("alert_no", name="uk_alert_no"),
        Index("idx_type", "alert_type"),
        Index("idx_status", "handle_status"),
        Index("idx_mat_wh", "material_code", "warehouse_code"),
        Index("idx_trigger_time", "trigger_time"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "库存预警记录表（AI 风险分析核心数据源）"},
    )

    alert_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="预警单号")
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="预警类型：缺货预警/超储预警/呆滞预警/效期预警")
    alert_level: Mapped[str] = mapped_column(String(16), nullable=False, comment="预警级别：一般/重要/紧急", server_default="一般")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码")
    warehouse_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="仓库名称")
    batch_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="涉及批次（效期/呆滞预警）")
    current_value: Mapped[Decimal] = mapped_column(DECIMAL(16,4), nullable=False, comment="当前值（当前库存/呆滞天数/剩余效期天数）")
    threshold_value: Mapped[Decimal] = mapped_column(DECIMAL(16,4), nullable=False, comment="阈值（最低库存/呆滞天数阈值/效期预警天数）")
    diff_value: Mapped[Decimal] = mapped_column(DECIMAL(16,4), nullable=False, comment="差值（缺口数量/超储数量/超期天数）")
    handle_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="处理状态：待处理/处理中/已关闭", server_default="待处理")
    handler: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="处理人")
    handle_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="处理时间")
    handle_remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="处理备注")
    trigger_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="触发时间", server_default=func.now())
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpSerialNumber(AuditColumns, ScopeColumns, ErpBase):
    """erp_serial_number — 序列号台账（U-07 新增：批次追溯）。"""

    __tablename__ = "erp_serial_number"
    __table_args__ = (
        UniqueConstraint("serial_no", name="uk_serial_no"),
        Index("idx_material", "material_code"),
        Index("idx_batch", "batch_no"),
        Index("idx_bill", "bill_no"),
        Index("idx_status", "sn_status"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "序列号台账（U-07 新增：批次追溯）"},
    )

    serial_no: Mapped[str] = mapped_column(String(64), nullable=False, comment="序列号（唯一）")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    batch_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="批次号")
    warehouse_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="当前仓库编码（业务字段）")
    bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源/去向单据号")
    sn_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="状态：在库/已出库/已退库/报废", server_default="在库")
    in_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="入库时间")
    out_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="出库时间")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpStocktakeDiff(AuditColumns, ScopeColumns, ErpBase):
    """erp_stocktake_diff — 盘点差异表（U-07 新增）。"""

    __tablename__ = "erp_stocktake_diff"
    __table_args__ = (
        UniqueConstraint("bill_no", "line_no", name="uk_stocktake_diff"),
        Index("idx_bill", "bill_no"),
        Index("idx_material", "material_code"),
        Index("idx_diff_type", "diff_type"),
        Index("idx_handle", "handle_status"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "盘点差异表（U-07 新增）"},
    )

    bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="盘点单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    warehouse_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="仓库编码（业务字段）")
    book_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="账面数量", server_default="0.0000")
    actual_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="实盘数量", server_default="0.0000")
    diff_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="差异数量（盘盈为正、盘亏为负）", server_default="0.0000")
    diff_type: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="差异类型：盘盈/盘亏/无差异")
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="差异原因")
    handle_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="处理状态：待处理/已调整/已忽略", server_default="待处理")


__all__ = ["ErpStockBillMain", "ErpStockBillDetail", "ErpStock", "ErpStockBatch", "ErpInventoryLedger", "ErpMaterialBorrow", "ErpVmiConsume", "ErpMaterialWhParam", "ErpStockAlert", "ErpSerialNumber", "ErpStocktakeDiff"]
