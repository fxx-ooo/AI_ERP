"""ERP 库 ORM 模型（T3 · 采购域）：5 张 erp_* 表。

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

class ErpMrpPlan(AuditColumns, ScopeColumns, ErpBase):
    """erp_mrp_plan — MRP物料需求计划表。"""

    __tablename__ = "erp_mrp_plan"
    __table_args__ = (
        UniqueConstraint("plan_no", name="uk_plan_no"),
        Index("idx_material", "material_code"),
        Index("idx_type", "plan_type"),
        Index("idx_status", "plan_status"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "MRP物料需求计划表"},
    )

    plan_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="计划单号")
    plan_date: Mapped[date] = mapped_column(Date, nullable=False, comment="计划日期")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    plan_type: Mapped[str] = mapped_column(String(16), nullable=False, comment="计划类型：采购建议/生产建议/委外建议")
    require_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="需求数量")
    suggest_supplier: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="建议供应商/委外商")
    require_date: Mapped[date] = mapped_column(Date, nullable=False, comment="需求日期")
    plan_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="状态：待确认/已下达/已关闭", server_default="待确认")
    source_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="需求来源：销售订单/预测/安全库存")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单号")
    converted_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已转执行单据数量", server_default="0.0000")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpPrMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_pr_main — 采购请购单主表。"""

    __tablename__ = "erp_pr_main"
    __table_args__ = (
        UniqueConstraint("pr_no", name="uk_pr_no"),
        Index("idx_dept", "dept_code"),
        Index("idx_applicant", "applicant"),
        Index("idx_status", "bill_status"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "采购请购单主表"},
    )

    pr_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="请购单号")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="申请部门编码（业务字段）")
    applicant: Mapped[str] = mapped_column(String(32), nullable=False, comment="申请人")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    total_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="请购总数量", server_default="0.0000")
    total_estimate_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="预估总金额", server_default="0.0000")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="状态：已创建/已审核/部分转单/全部转单/已关闭/已驳回", server_default="已创建")
    require_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="需求日期")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单号（MRP计划）")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")


class ErpPrDetail(AuditColumns, ErpBase):
    """erp_pr_detail — 采购请购单明细表。"""

    __tablename__ = "erp_pr_detail"
    __table_args__ = (
        UniqueConstraint("pr_no", "line_no", name="uk_pr_line"),
        Index("idx_pr", "pr_no"),
        Index("idx_material", "material_code"),
        {"comment": "采购请购单明细表"},
    )

    pr_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="请购单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    pr_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="请购数量")
    converted_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已转采购订单数量", server_default="0.0000")
    estimate_price: Mapped[Decimal | None] = mapped_column(DECIMAL(12,4), nullable=True, comment="预估单价")
    require_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="需求日期")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpPoMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_po_main — 采购订单主表（演示脚本呆滞/交期预警场景）。"""

    __tablename__ = "erp_po_main"
    __table_args__ = (
        UniqueConstraint("order_no", name="uk_order_no"),
        Index("idx_supplier", "supplier_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_buyer", "buyer_code"),
        Index("idx_status", "bill_status"),
        Index("idx_require_date", "require_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "采购订单主表（演示脚本呆滞/交期预警场景）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="采购订单号")
    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="供应商编码")
    supplier_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="供应商名称")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="采购部门编码（业务字段）")
    buyer_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="采购员编码（业务字段）")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    total_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="订单总数量", server_default="0.0000")
    total_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="订单总金额（不含税）", server_default="0.0000")
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="税额", server_default="0.0000")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="单据状态：已创建/已审核/部分到货/全部到货/已关闭", server_default="已创建")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单号（请购单/MRP计划）")
    require_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="整体要求到货日期")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")


class ErpPoDetail(AuditColumns, ErpBase):
    """erp_po_detail — 采购订单明细表。"""

    __tablename__ = "erp_po_detail"
    __table_args__ = (
        UniqueConstraint("order_no", "line_no", name="uk_order_line"),
        Index("idx_order", "order_no"),
        Index("idx_material", "material_code"),
        Index("idx_warehouse", "warehouse_code"),
        {"comment": "采购订单明细表"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="采购订单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    order_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="采购数量")
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(12,4), nullable=False, comment="不含税单价")
    line_amount: Mapped[Decimal] = mapped_column(DECIMAL(16,4), nullable=False, comment="行金额")
    received_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已到货数量", server_default="0.0000")
    unreceived_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="未到货数量", server_default="0.0000")
    require_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="本行要求到货日期")
    warehouse_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="入库仓库编码")
    source_pr_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源请购单号")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


__all__ = ["ErpMrpPlan", "ErpPrMain", "ErpPrDetail", "ErpPoMain", "ErpPoDetail"]
