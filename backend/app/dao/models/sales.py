"""ERP 库 ORM 模型（T3 · 销售域）：2 张 erp_* 表。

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

class ErpSoMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_so_main — 销售订单主表（R-14 提到一期）。"""

    __tablename__ = "erp_so_main"
    __table_args__ = (
        UniqueConstraint("order_no", name="uk_order_no"),
        Index("idx_customer", "customer_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_salesman", "salesman_code"),
        Index("idx_status", "bill_status"),
        Index("idx_delivery_date", "delivery_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "销售订单主表（R-14 提到一期）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="销售订单号")
    customer_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="客户编码")
    customer_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="客户名称")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="销售部门编码（业务字段）")
    salesman_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="销售员编码（业务字段）")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    total_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="订单总数量", server_default="0.0000")
    total_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,6), nullable=True, comment="订单总金额（不含税）", server_default="0.0000")
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,6), nullable=True, comment="税额", server_default="0.0000")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="单据状态：已创建/已审核/部分发货/全部发货/已关闭", server_default="已创建")
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="整体交货日期")
    delivery_address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="收货地址")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单号")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")


class ErpSoDetail(AuditColumns, ErpBase):
    """erp_so_detail — 销售订单明细表（R-14 提到一期）。"""

    __tablename__ = "erp_so_detail"
    __table_args__ = (
        UniqueConstraint("order_no", "line_no", name="uk_order_line"),
        Index("idx_order", "order_no"),
        Index("idx_material", "material_code"),
        Index("idx_warehouse", "warehouse_code"),
        {"comment": "销售订单明细表（R-14 提到一期）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="销售订单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    order_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="订单数量")
    delivered_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已发货数量", server_default="0.0000")
    undelivered_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="未发货数量", server_default="0.0000")
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(16,6), nullable=False, comment="不含税单价")
    line_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,6), nullable=False, comment="行金额")
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="本行交货日期")
    warehouse_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="出库仓库")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


__all__ = ["ErpSoMain", "ErpSoDetail"]
