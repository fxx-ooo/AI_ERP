"""ERP 库 ORM 模型（T3 · 财务域）：12 张 erp_* 表。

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

class ErpAccountSubject(AuditColumns, ErpBase):
    """erp_account_subject — 会计科目表。"""

    __tablename__ = "erp_account_subject"
    __table_args__ = (
        UniqueConstraint("subject_code", name="uk_subject_code"),
        Index("idx_type", "subject_type"),
        Index("idx_parent", "parent_subject_code"),
        {"comment": "会计科目表"},
    )

    subject_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="科目编码")
    subject_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="科目名称")
    mnemonic_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="助记码")
    subject_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="科目类型：资产/负债/共同/权益/成本/损益")
    balance_direction: Mapped[str] = mapped_column(String(8), nullable=False, comment="余额方向：借/贷", server_default="借")
    subject_level: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="科目级次", server_default="1")
    parent_subject_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="上级科目编码")
    is_cash: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否现金科目：1是 0否", server_default="0")
    is_auxiliary: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否辅助核算：1是 0否", server_default="0")
    auxiliary_type: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="辅助核算类型：客户/供应商/部门/人员")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpVoucherMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_voucher_main — 记账凭证主表。"""

    __tablename__ = "erp_voucher_main"
    __table_args__ = (
        UniqueConstraint("voucher_no", name="uk_voucher_no"),
        Index("idx_period", "period"),
        Index("idx_status", "bill_status"),
        Index("idx_creator", "creator"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "记账凭证主表"},
    )

    voucher_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="凭证编号")
    voucher_word: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="凭证字：记/收/付/转", server_default="记")
    period: Mapped[str] = mapped_column(String(7), nullable=False, comment="会计期间：YYYY-MM")
    voucher_date: Mapped[date] = mapped_column(Date, nullable=False, comment="凭证日期")
    attachment_count: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="附件张数", server_default="0")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    bookkeeper: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="记账人")
    book_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="记账时间")
    total_debit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="借方合计", server_default="0")
    total_credit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="贷方合计", server_default="0")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="状态：已创建/已审核/已记账/已作废", server_default="已创建")
    source_bill_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单据类型")
    source_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单据号")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="摘要")


class ErpVoucherDetail(AuditColumns, ErpBase):
    """erp_voucher_detail — 记账凭证明细表。"""

    __tablename__ = "erp_voucher_detail"
    __table_args__ = (
        UniqueConstraint("voucher_no", "line_no", name="uk_voucher_line"),
        Index("idx_voucher", "voucher_no"),
        Index("idx_subject", "subject_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_emp", "emp_code"),
        {"comment": "记账凭证明细表"},
    )

    voucher_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="凭证编号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    subject_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="科目编码")
    subject_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="科目名称")
    digest: Mapped[str] = mapped_column(String(255), nullable=False, comment="摘要")
    debit_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="借方金额", server_default="0")
    credit_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="贷方金额", server_default="0")
    customer_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="客户辅助核算")
    supplier_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="供应商辅助核算")
    dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="部门辅助核算")
    emp_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="人员辅助核算")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpAccountBalance(AuditColumns, ScopeColumns, ErpBase):
    """erp_account_balance — 科目余额表（科目余额波动分析数据源）。"""

    __tablename__ = "erp_account_balance"
    __table_args__ = (
        UniqueConstraint("period", "subject_code", name="uk_period_subject"),
        Index("idx_period", "period"),
        Index("idx_subject", "subject_code"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "科目余额表（科目余额波动分析数据源）"},
    )

    period: Mapped[str] = mapped_column(String(7), nullable=False, comment="会计期间：YYYY-MM")
    subject_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="科目编码")
    subject_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="科目名称")
    begin_debit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="期初借方余额", server_default="0")
    begin_credit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="期初贷方余额", server_default="0")
    current_debit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="本期借方发生额", server_default="0")
    current_credit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="本期贷方发生额", server_default="0")
    end_debit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="期末借方余额", server_default="0")
    end_credit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="期末贷方余额", server_default="0")
    year_debit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="本年借方累计", server_default="0")
    year_credit: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="本年贷方累计", server_default="0")


class ErpExpenseMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_expense_main — 费用报销单主表（费用报销合规检查数据源）。"""

    __tablename__ = "erp_expense_main"
    __table_args__ = (
        UniqueConstraint("expense_no", name="uk_expense_no"),
        Index("idx_applicant", "applicant"),
        Index("idx_dept", "dept_code"),
        Index("idx_status", "bill_status"),
        Index("idx_type", "expense_type"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "费用报销单主表（费用报销合规检查数据源）"},
    )

    expense_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="报销单号")
    applicant: Mapped[str] = mapped_column(String(32), nullable=False, comment="报销人编码")
    applicant_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="报销人姓名")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门")
    expense_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="报销类型：差旅费/招待费/办公费/交通费")
    total_amount: Mapped[Decimal] = mapped_column(DECIMAL(12,2), nullable=False, comment="报销总金额")
    bill_date: Mapped[date] = mapped_column(Date, nullable=False, comment="单据日期")
    create_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="制单时间", server_default=func.now())
    audit_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="审核时间")
    payee: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="出纳付款人")
    pay_time: Mapped[date | None] = mapped_column(Date, nullable=True, comment="付款时间")
    bill_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="状态：已创建/审核中/已审核/已付款/已驳回", server_default="已创建")
    related_project: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="关联项目")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="报销事由")


class ErpExpenseDetail(AuditColumns, ErpBase):
    """erp_expense_detail — 费用报销单明细表。"""

    __tablename__ = "erp_expense_detail"
    __table_args__ = (
        UniqueConstraint("expense_no", "line_no", name="uk_expense_line"),
        Index("idx_expense", "expense_no"),
        Index("idx_item", "expense_item"),
        {"comment": "费用报销单明细表"},
    )

    expense_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="报销单号")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    expense_item: Mapped[str] = mapped_column(String(64), nullable=False, comment="费用项目")
    amount: Mapped[Decimal] = mapped_column(DECIMAL(12,2), nullable=False, comment="金额")
    happen_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="发生日期")
    place: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="发生地点")
    invoice_count: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="发票张数", server_default="0")
    is_standard: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否符合标准：1是 0否", server_default="1")
    exceed_reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="超标原因")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpReceivableLedger(AuditColumns, ScopeColumns, ErpBase):
    """erp_receivable_ledger — 应收账款台账（账龄与风险分级数据源）。"""

    __tablename__ = "erp_receivable_ledger"
    __table_args__ = (
        UniqueConstraint("ledger_no", name="uk_ledger_no"),
        Index("idx_customer", "customer_code"),
        Index("idx_due_date", "due_date"),
        Index("idx_status", "bill_status"),
        Index("idx_age", "age_days"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "应收账款台账（账龄与风险分级数据源）"},
    )

    ledger_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="台账单号")
    customer_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="客户编码")
    customer_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="客户名称")
    related_bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="关联销售单号")
    receivable_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,2), nullable=False, comment="应收金额")
    received_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="已收金额", server_default="0")
    balance_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,2), nullable=False, comment="未收余额")
    bill_date: Mapped[date] = mapped_column(Date, nullable=False, comment="立账日期")
    due_date: Mapped[date] = mapped_column(Date, nullable=False, comment="到期日期")
    age_days: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="账龄天数", server_default="0")
    is_overdue: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="是否逾期：1是 0否", server_default="0")
    bill_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="状态：未结清/部分结清/已结清", server_default="未结清")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpPayableLedger(AuditColumns, ScopeColumns, ErpBase):
    """erp_payable_ledger — 应付账款台账。"""

    __tablename__ = "erp_payable_ledger"
    __table_args__ = (
        UniqueConstraint("ledger_no", name="uk_ledger_no"),
        Index("idx_supplier", "supplier_code"),
        Index("idx_due_date", "due_date"),
        Index("idx_status", "bill_status"),
        Index("idx_age", "age_days"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "应付账款台账"},
    )

    ledger_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="台账单号")
    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="供应商编码")
    supplier_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="供应商名称")
    related_bill_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="关联采购单号")
    payable_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,2), nullable=False, comment="应付金额")
    paid_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="已付金额", server_default="0")
    balance_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,2), nullable=False, comment="未付余额")
    bill_date: Mapped[date] = mapped_column(Date, nullable=False, comment="立账日期")
    due_date: Mapped[date] = mapped_column(Date, nullable=False, comment="到期日期")
    age_days: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="账龄天数", server_default="0")
    bill_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="状态：未结清/部分结清/已结清", server_default="未结清")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    match_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="勾稽状态：未勾稽/部分勾稽/已勾稽 [v1.2 新增]", server_default="未勾稽")
    invoice_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="关联发票号 → erp_invoice_main.invoice_no [v1.2 新增]")


class ErpInvoiceMain(AuditColumns, ScopeColumns, ErpBase):
    """erp_invoice_main — 采购发票主表（U-07 新增）。"""

    __tablename__ = "erp_invoice_main"
    __table_args__ = (
        UniqueConstraint("invoice_no", name="uk_invoice_no"),
        Index("idx_supplier", "supplier_code"),
        Index("idx_invoice_date", "invoice_date"),
        Index("idx_match", "match_status"),
        Index("idx_related", "related_bill_no"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "采购发票主表（U-07 新增）"},
    )

    invoice_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="发票号")
    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="供应商编码")
    invoice_type: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="发票类型", server_default="增值税专用发票")
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False, comment="开票日期")
    total_amount: Mapped[Decimal] = mapped_column(DECIMAL(18,2), nullable=False, comment="价税合计")
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="税额", server_default="0.00")
    match_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="勾稽状态：未勾稽/部分勾稽/已勾稽", server_default="未勾稽")
    related_bill_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="关联采购单号")
    red_invoice_flag: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="红字发票标记：1是 0否", server_default="0")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpInvoiceDetail(AuditColumns, ErpBase):
    """erp_invoice_detail — 采购发票明细（U-07 新增；E-02 明细表不补锚点，随主表 invoice_no 过滤）。"""

    __tablename__ = "erp_invoice_detail"
    __table_args__ = (
        UniqueConstraint("invoice_no", "line_no", name="uk_invoice_detail"),
        Index("idx_invoice_no", "invoice_no"),
        Index("idx_material", "material_code"),
        {"comment": "采购发票明细（U-07 新增；E-02 明细表不补锚点，随主表 invoice_no 过滤）"},
    )

    invoice_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="发票号（关联 erp_invoice_main）")
    line_no: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="行号")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="数量", server_default="0.0000")
    unit_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18,4), nullable=True, comment="单价", server_default="0.0000")
    amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="金额", server_default="0.00")
    tax_rate: Mapped[Decimal | None] = mapped_column(DECIMAL(8,4), nullable=True, comment="税率")


class ErpSupplierPrice(AuditColumns, ScopeColumns, ErpBase):
    """erp_supplier_price — 供应商价格主表（U-07 新增：协议价/阶梯价）。"""

    __tablename__ = "erp_supplier_price"
    __table_args__ = (
        UniqueConstraint("supplier_code", "material_code", "price_type", "min_qty", "effective_date", name="uk_supplier_price"),
        Index("idx_supplier", "supplier_code"),
        Index("idx_material", "material_code"),
        Index("idx_effective", "effective_date"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "供应商价格主表（U-07 新增：协议价/阶梯价）"},
    )

    supplier_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="供应商编码")
    material_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="物料编码")
    price_type: Mapped[str] = mapped_column(String(16), nullable=False, comment="价格类型：agreement 协议价 / tier 阶梯价", server_default="agreement")
    min_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="阶梯起订量", server_default="0.0000")
    max_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="阶梯上限量（NULL 不限）")
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(18,4), nullable=False, comment="含税单价")
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="币种", server_default="CNY")
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, comment="生效日期")
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="失效日期")
    status: Mapped[int | None] = mapped_column(TINYINT, nullable=True, comment="状态：1启用 0停用", server_default="1")


class ErpCostAllocation(AuditColumns, ScopeColumns, ErpBase):
    """erp_cost_allocation — 生产成本归集表（U-07 新增）。"""

    __tablename__ = "erp_cost_allocation"
    __table_args__ = (
        UniqueConstraint("order_no", "period", "cost_type", name="uk_cost_allocation"),
        Index("idx_period", "period"),
        Index("idx_product", "product_code"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "生产成本归集表（U-07 新增）"},
    )

    order_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="生产工单号")
    period: Mapped[str] = mapped_column(String(16), nullable=False, comment="成本期间（YYYY-MM）")
    product_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="产品编码")
    cost_type: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="成本类型", server_default="制造成本")
    material_cost: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="材料成本", server_default="0.00")
    labor_cost: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="人工成本", server_default="0.00")
    overhead_cost: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="制造费用", server_default="0.00")
    total_cost: Mapped[Decimal | None] = mapped_column(DECIMAL(18,2), nullable=True, comment="总成本", server_default="0.00")
    finish_qty: Mapped[Decimal | None] = mapped_column(DECIMAL(16,4), nullable=True, comment="完工数量", server_default="0.0000")
    unit_cost: Mapped[Decimal | None] = mapped_column(DECIMAL(18,4), nullable=True, comment="单位成本", server_default="0.0000")


__all__ = ["ErpAccountSubject", "ErpVoucherMain", "ErpVoucherDetail", "ErpAccountBalance", "ErpExpenseMain", "ErpExpenseDetail", "ErpReceivableLedger", "ErpPayableLedger", "ErpInvoiceMain", "ErpInvoiceDetail", "ErpSupplierPrice", "ErpCostAllocation"]
