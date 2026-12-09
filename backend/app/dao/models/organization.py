"""ERP 库 ORM 模型（T3 · 组织/权限/主数据）：13 张 erp_* 表。

由 backend/scripts/gen_erp_models.py 从 database/02_schema_erp.sql 自动生成，勿手工修改。
列定义 / 索引 / 唯一约束逐字对齐 DDL；六通用字段走 AuditColumns mixin。
零物理外键；同步 Session + pymysql（R-30 受控变更）。
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT, DECIMAL
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, ErpBase

class ErpDepartment(AuditColumns, ErpBase):
    """erp_department — ERP部门档案表。"""

    __tablename__ = "erp_department"
    __table_args__ = (
        UniqueConstraint("dept_code", name="uk_dept_code"),
        Index("idx_parent", "parent_dept_code"),
        Index("idx_type", "dept_type"),
        Index("idx_deleted", "is_deleted"),
        {"comment": "ERP部门档案表"},
    )

    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="部门编码")
    dept_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="部门名称")
    parent_dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="上级部门编码")
    dept_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="部门类型：生产/采购/仓储/销售/财务/行政")
    dept_head: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="部门负责人")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpEmployee(AuditColumns, ErpBase):
    """erp_employee — ERP人员档案表（业务员维度 emp_code 来源，T-23）。"""

    __tablename__ = "erp_employee"
    __table_args__ = (
        UniqueConstraint("emp_code", name="uk_emp_code"),
        UniqueConstraint("login_account", name="uk_login_account"),
        Index("idx_dept", "dept_code"),
        Index("idx_post", "post_code"),
        Index("idx_entry", "entry_date"),
        Index("idx_deleted", "is_deleted"),
        {"comment": "ERP人员档案表（业务员维度 emp_code 来源，T-23）"},
    )

    emp_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="人员编码（ERP用户唯一标识）")
    emp_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="人员姓名")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门编码")
    post_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="岗位编码")
    position: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="岗位名称")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    email: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="邮箱")
    login_account: Mapped[str] = mapped_column(String(64), nullable=False, comment="ERP登录账号")
    entry_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="入职日期")
    regular_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="转正日期")
    leave_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="离职日期")
    education: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="最高学历")
    work_years: Mapped[Decimal | None] = mapped_column(DECIMAL(4,1), nullable=True, comment="司龄（年）", server_default="0")
    id_card: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="身份证号（脱敏存储）")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1在职 0离职", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpRole(AuditColumns, ErpBase):
    """erp_role — ERP角色表（R-13：data_scope 辅助，三维见 erp_data_permission）。"""

    __tablename__ = "erp_role"
    __table_args__ = (
        UniqueConstraint("role_code", name="uk_role_code"),
        Index("idx_status", "status"),
        {"comment": "ERP角色表（R-13：data_scope 辅助，三维见 erp_data_permission）"},
    )

    role_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="角色编码")
    role_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="角色名称")
    data_scope: Mapped[str] = mapped_column(String(16), nullable=False, comment="数据权限范围：全部/本部门/本部门及下级/本人（R-13 降级为组织层级辅助字段，主过滤以三维为准）", server_default="本人")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpEmpRole(AuditColumns, ErpBase):
    """erp_emp_role — ERP人员角色关联表。"""

    __tablename__ = "erp_emp_role"
    __table_args__ = (
        UniqueConstraint("emp_code", "role_code", name="uk_emp_role"),
        Index("idx_emp", "emp_code"),
        Index("idx_role", "role_code"),
        {"comment": "ERP人员角色关联表"},
    )

    emp_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="人员编码")
    role_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="角色编码")


class ErpDataPermission(AuditColumns, ErpBase):
    """erp_data_permission — ERP数据权限规则表（R-13 三维权限）。"""

    __tablename__ = "erp_data_permission"
    __table_args__ = (
        UniqueConstraint("role_code", "business_type", "permission_dimension", "dimension_value", name="uk_role_biz_dim"),
        Index("idx_role", "role_code"),
        Index("idx_dim", "permission_dimension"),
        {"comment": "ERP数据权限规则表（R-13 三维权限）"},
    )

    role_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="角色编码")
    business_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="业务类型：purchase/sale/workorder/stock/finance/hr")
    permission_dimension: Mapped[str] = mapped_column(String(32), nullable=False, comment="权限维度：org(组织)/warehouse(仓库)/employee(业务员)；R-13 原 dept/emp 已迁移")
    dimension_value: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="维度取值：组织/仓库/人员编码；NULL 表示按 data_scope 动态判定")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpMaterial(AuditColumns, ErpBase):
    """erp_material — ERP物料主数据表。"""

    __tablename__ = "erp_material"
    __table_args__ = (
        UniqueConstraint("material_code", name="uk_material_code"),
        Index("idx_category", "category"),
        Index("idx_attr", "material_attr"),
        Index("idx_status", "status"),
        Index("idx_deleted", "is_deleted"),
        {"comment": "ERP物料主数据表"},
    )

    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="物料名称")
    spec: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="规格型号")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, comment="计量单位")
    category: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="物料分类：原材料/半成品/产成品/辅料")
    material_attr: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="物料属性：外购/自制/委外")
    abc_class: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="ABC分类：A/B/C")
    valuation_method: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="计价方式：移动加权平均/月末一次加权平均/先进先出/个别计价", server_default="移动加权平均")
    is_batch_manage: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否批次管理：1是 0否", server_default="0")
    serial_managed: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否序列号管理：1是 0否 [v1.2 新增 U-07]", server_default="0")
    is_shelf_life_manage: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否效期管理：1是 0否", server_default="0")
    default_warehouse: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="默认仓库编码")
    safety_stock: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="全局安全库存", server_default="0.0000")
    min_stock: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="全局最低库存", server_default="0.0000")
    max_stock: Mapped[Decimal | None] = mapped_column(DECIMAL(14,4), nullable=True, comment="全局最高库存", server_default="0.0000")
    buyer: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="采购员编码")
    planner: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="计划员编码")
    cost_price: Mapped[Decimal | None] = mapped_column(DECIMAL(12,4), nullable=True, comment="参考单位成本价", server_default="0.0000")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpWarehouse(AuditColumns, ErpBase):
    """erp_warehouse — ERP仓库主数据表（仓库维度 warehouse_code 来源，T-23）。"""

    __tablename__ = "erp_warehouse"
    __table_args__ = (
        UniqueConstraint("warehouse_code", name="uk_warehouse_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_type", "warehouse_type"),
        Index("idx_vmi", "is_vmi"),
        {"comment": "ERP仓库主数据表（仓库维度 warehouse_code 来源，T-23）"},
    )

    warehouse_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="仓库编码")
    warehouse_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="仓库名称")
    warehouse_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="仓库类型：原材料仓/成品仓/半成品仓/车间仓/不良品仓")
    dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="所属部门编码")
    warehouse_manager: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="仓库负责人")
    workshop: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="所属车间")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="仓库地址")
    is_vmi: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否VMI仓：1是 0否", server_default="0")
    belong_supplier: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="归属供应商编码（VMI仓必填）")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpSupplier(AuditColumns, ErpBase):
    """erp_supplier — ERP供应商主数据表。"""

    __tablename__ = "erp_supplier"
    __table_args__ = (
        UniqueConstraint("supplier_code", name="uk_supplier_code"),
        Index("idx_type", "supplier_type"),
        Index("idx_status", "status"),
        {"comment": "ERP供应商主数据表"},
    )

    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="供应商编码")
    supplier_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="供应商名称")
    supplier_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="供应商分类：原材料/辅料/设备/服务")
    contact: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系人")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="地址")
    bank_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行")
    bank_account: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="银行账号")
    tax_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="税号")
    credit_level: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="信用等级")
    payment_days: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="账期天数", server_default="30")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpCustomer(AuditColumns, ErpBase):
    """erp_customer — ERP客户主数据表。"""

    __tablename__ = "erp_customer"
    __table_args__ = (
        UniqueConstraint("customer_code", name="uk_customer_code"),
        Index("idx_type", "customer_type"),
        Index("idx_status", "status"),
        {"comment": "ERP客户主数据表"},
    )

    customer_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="客户编码")
    customer_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="客户名称")
    customer_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="客户分类：经销商/直销/终端/电商")
    contact: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系人")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="收货地址")
    bank_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行")
    bank_account: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="银行账号")
    tax_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="税号")
    credit_level: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="信用等级")
    credit_limit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,6), nullable=True, comment="信用额度", server_default="0.0000")
    payment_days: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="账期天数", server_default="30")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpWorkshop(AuditColumns, ErpBase):
    """erp_workshop — 车间/工作中心档案表。"""

    __tablename__ = "erp_workshop"
    __table_args__ = (
        UniqueConstraint("workshop_code", name="uk_workshop_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_type", "workshop_type"),
        {"comment": "车间/工作中心档案表"},
    )

    workshop_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="车间/工作中心编码")
    workshop_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="车间/工作中心名称")
    workshop_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="类型：加工车间/装配车间/委外车间/质检工位")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门编码")
    manager: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="车间负责人")
    capacity_per_day: Mapped[Decimal | None] = mapped_column(DECIMAL(12,4), nullable=True, comment="日产能（标准工时/产量）")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpProcess(AuditColumns, ErpBase):
    """erp_process — 工序档案表。"""

    __tablename__ = "erp_process"
    __table_args__ = (
        UniqueConstraint("process_code", name="uk_process_code"),
        Index("idx_type", "process_type"),
        {"comment": "工序档案表"},
    )

    process_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="工序编码")
    process_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="工序名称")
    process_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="工序类型：加工/装配/检验/包装")
    standard_hour: Mapped[Decimal | None] = mapped_column(DECIMAL(8,4), nullable=True, comment="标准工时（小时）")
    default_workshop: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="默认执行车间")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpOutsourceSupplier(AuditColumns, ErpBase):
    """erp_outsource_supplier — 委外商档案表。"""

    __tablename__ = "erp_outsource_supplier"
    __table_args__ = (
        UniqueConstraint("supplier_code", name="uk_supplier_code"),
        Index("idx_status", "status"),
        {"comment": "委外商档案表"},
    )

    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="委外商编码")
    supplier_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="委外商名称")
    cooperate_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="合作类型：来料加工/包工包料")
    contact: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系人")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    settlement_method: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="结算方式：按月结算/按单结算")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpPost(AuditColumns, ErpBase):
    """erp_post — 岗位档案表。"""

    __tablename__ = "erp_post"
    __table_args__ = (
        UniqueConstraint("post_code", name="uk_post_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_type", "post_type"),
        {"comment": "岗位档案表"},
    )

    post_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="岗位编码")
    post_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="岗位名称")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门编码")
    post_level: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="岗位等级")
    post_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="岗位类型：管理岗/技术岗/操作岗/职能岗")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


__all__ = ["ErpDepartment", "ErpEmployee", "ErpRole", "ErpEmpRole", "ErpDataPermission", "ErpMaterial", "ErpWarehouse", "ErpSupplier", "ErpCustomer", "ErpWorkshop", "ErpProcess", "ErpOutsourceSupplier", "ErpPost"]
