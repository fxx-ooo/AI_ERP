"""ERP 库 ORM 模型（T3 · 生产域）：8 张 erp_* 表。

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

class ErpBom(AuditColumns, ErpBase):
    """erp_bom — 产品BOM表（支持多层级多子项；BOM缺料计算数据源）。"""

    __tablename__ = "erp_bom"
    __table_args__ = (
        UniqueConstraint("product_code", "bom_version", "child_material_code", name="uk_prod_version_child"),
        Index("idx_product", "product_code"),
        Index("idx_bom_id", "bom_id"),
        {"comment": "产品BOM表（支持多层级多子项；BOM缺料计算数据源）"},
    )

    bom_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="BOM唯一ID")
    bom_version: Mapped[str] = mapped_column(String(32), nullable=False, comment="BOM版本号", server_default="V1.0")
    product_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="父项产品编码（成品/半成品）")
    product_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="父项产品名称")
    child_material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="子项物料编码")
    child_material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="子项物料名称")
    child_material_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="子项类型：自制/外购/委外")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="子项计量单位")
    dosage: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="单位用量（生产1个父项所需数量）")
    loss_rate: Mapped[Decimal | None] = mapped_column(DECIMAL(6,4), nullable=True, comment="损耗率", server_default="0.0000")
    bom_level: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="BOM层级：0成品 1一级子件 2二级子件", server_default="1")
    parent_bom_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="上级BOM ID")
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, comment="生效日期")
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="失效日期")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpRouting(AuditColumns, ErpBase):
    """erp_routing — 产品工艺路线表。"""

    __tablename__ = "erp_routing"
    __table_args__ = (
        UniqueConstraint("product_code", "routing_version", "seq_no", name="uk_prod_version_seq"),
        Index("idx_routing_id", "routing_id"),
        {"comment": "产品工艺路线表"},
    )

    routing_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="工艺路线ID")
    product_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="产品编码")
    routing_version: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="工艺版本", server_default="V1.0")
    seq_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="工序顺序号")
    process_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="工序编码")
    process_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="工序名称")
    workshop_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="执行车间编码")
    standard_hour: Mapped[Decimal] = mapped_column(DECIMAL(8,4), nullable=False, comment="单件标准工时")
    is_inspection: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否质检工序：1是 0否", server_default="0")
    is_key_process: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否关键工序：1是 0否", server_default="0")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpWoMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_wo_main — 生产工单主表（延期工单/缺料计算场景）。"""

    __tablename__ = "erp_wo_main"
    __table_args__ = (
        UniqueConstraint("order_no", name="uk_order_no"),
        Index("idx_workshop", "workshop_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_planner", "planner_code"),
        Index("idx_status", "bill_status"),
        Index("idx_plan_end", "plan_end_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "生产工单主表（延期工单/缺料计算场景）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="工单号")
    product_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="产品编码")
    product_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="产品名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    plan_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="计划生产数量")
    finish_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已完工入库数量", server_default="0.0000")
    scrap_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="报废数量", server_default="0.0000")
    workshop_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="生产车间编码")
    workshop_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="车间名称")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门编码（业务字段）")
    planner_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="计划员编码（业务字段）")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    plan_start_date: Mapped[date] = mapped_column(Date, nullable=False, comment="计划开工日期")
    plan_end_date: Mapped[date] = mapped_column(Date, nullable=False, comment="计划完工日期")
    actual_start_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际开工日期")
    actual_end_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际完工日期")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="工单状态：计划/已下达/执行中/已完工/已关闭", server_default="计划")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单号（销售订单/MRP计划）")
    bom_version: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="使用BOM版本")
    routing_version: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="使用工艺版本")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")


class ErpWoMaterial(AuditColumns, ErpBase):
    """erp_wo_material — 工单物料需求明细表。"""

    __tablename__ = "erp_wo_material"
    __table_args__ = (
        UniqueConstraint("order_no", "line_no", name="uk_wo_line"),
        Index("idx_wo", "order_no"),
        Index("idx_material", "material_code"),
        Index("idx_warehouse", "warehouse_code"),
        {"comment": "工单物料需求明细表"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="工单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="子项物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="子项物料名称")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    require_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="需求总数量（含损耗）")
    picked_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已领料数量", server_default="0.0000")
    unpicked_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="未领料数量", server_default="0.0000")
    loss_rate: Mapped[Decimal | None] = mapped_column(DECIMAL(6,4), nullable=True, comment="损耗率", server_default="0.0000")
    warehouse_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="发料仓库")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpWoProcess(AuditColumns, ErpBase):
    """erp_wo_process — 工单工序执行明细表。"""

    __tablename__ = "erp_wo_process"
    __table_args__ = (
        UniqueConstraint("order_no", "seq_no", name="uk_wo_seq"),
        Index("idx_wo", "order_no"),
        Index("idx_status", "process_status"),
        {"comment": "工单工序执行明细表"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="工单号")
    seq_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="工序顺序号")
    process_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="工序编码")
    process_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="工序名称")
    workshop_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="执行车间")
    plan_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="计划加工数量")
    finish_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已完工数量", server_default="0.0000")
    scrap_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="报废数量", server_default="0.0000")
    plan_start_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="计划开始时间")
    plan_end_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="计划完成时间")
    actual_start_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际开始时间")
    actual_end_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际完成时间")
    process_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="工序状态：待加工/加工中/已完工/已质检/延期", server_default="待加工")
    operator: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="操作工")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpOutsourceOrder(AuditColumns, ScopeColumns, ErpBase):
    """erp_outsource_order — 委外工单主表。"""

    __tablename__ = "erp_outsource_order"
    __table_args__ = (
        UniqueConstraint("order_no", name="uk_order_no"),
        Index("idx_supplier", "supplier_code"),
        Index("idx_status", "bill_status"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "委外工单主表"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="委外工单号")
    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="委外商编码")
    supplier_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="委外商名称")
    product_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="加工产品编码")
    product_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="加工产品名称")
    plan_qty: Mapped[Decimal] = mapped_column(DECIMAL(14,4), nullable=False, comment="计划加工数量")
    finish_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="已完工入库数量", server_default="0.0000")
    unit_process_fee: Mapped[Decimal | None] = mapped_column(DECIMAL(12,4), nullable=True, comment="单位加工费", server_default="0.0000")
    total_fee: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="总加工费", server_default="0.0000")
    plan_send_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="计划发料日期")
    plan_receive_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="计划完工日期")
    actual_send_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际发料日期")
    actual_receive_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="实际完工日期")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="状态：已创建/已发料/加工中/部分入库/全部入库/已关闭", server_default="已创建")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单号（MRP计划）")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")


class ErpWoByproduct(AuditColumns, ScopeColumns, ErpBase):
    """erp_wo_byproduct — 工单副产品表（U-07 新增）。"""

    __tablename__ = "erp_wo_byproduct"
    __table_args__ = (
        UniqueConstraint("order_no", "line_no", name="uk_wo_byproduct"),
        Index("idx_order", "order_no"),
        Index("idx_material", "material_code"),
        Index("idx_bill", "bill_no"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "工单副产品表（U-07 新增）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="生产工单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="副产品物料编码")
    qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="副产品数量", server_default="0.0000")
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="计量单位")
    warehouse_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="入库仓库编码（业务字段）")
    bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="副产品入库单号")


class ErpWoChangeLog(AuditColumns, ScopeColumns, ErpBase):
    """erp_wo_change_log — 工单变更历史（U-07 新增）。"""

    __tablename__ = "erp_wo_change_log"
    __table_args__ = (
        Index("idx_order", "order_no"),
        Index("idx_change_type", "change_type"),
        Index("idx_change_time", "change_time"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "工单变更历史（U-07 新增）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="生产工单号")
    change_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="变更类型：数量/交期/工艺/备注")
    field_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="变更字段名")
    before_value: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="变更前值")
    after_value: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="变更后值")
    change_reason: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="变更原因")
    operator: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="操作人")
    change_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="变更时间", server_default=func.now())


__all__ = ["ErpBom", "ErpRouting", "ErpWoMain", "ErpWoMaterial", "ErpWoProcess", "ErpOutsourceOrder", "ErpWoByproduct", "ErpWoChangeLog"]
