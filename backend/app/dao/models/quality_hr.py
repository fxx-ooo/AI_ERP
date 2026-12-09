"""ERP 库 ORM 模型（T3 · 质量/人事域）：2 张 erp_* 表。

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

class ErpAttendanceRecord(AuditColumns, ScopeColumns, ErpBase):
    """erp_attendance_record — 员工月度考勤表。"""

    __tablename__ = "erp_attendance_record"
    __table_args__ = (
        UniqueConstraint("emp_code", "attend_month", name="uk_emp_month"),
        Index("idx_dept", "dept_code"),
        Index("idx_month", "attend_month"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "员工月度考勤表"},
    )

    record_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="考勤记录单号")
    emp_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="人员编码")
    emp_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="人员姓名")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门")
    attend_month: Mapped[str] = mapped_column(String(7), nullable=False, comment="考勤月份：YYYY-MM")
    work_days: Mapped[Decimal | None] = mapped_column(DECIMAL(4,1), nullable=True, comment="应出勤天数", server_default="0")
    actual_days: Mapped[Decimal | None] = mapped_column(DECIMAL(4,1), nullable=True, comment="实际出勤天数", server_default="0")
    late_times: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="迟到次数", server_default="0")
    early_leave_times: Mapped[int | None] = mapped_column(INTEGER, nullable=True, comment="早退次数", server_default="0")
    absent_days: Mapped[Decimal | None] = mapped_column(DECIMAL(4,1), nullable=True, comment="旷工天数", server_default="0")
    leave_days: Mapped[Decimal | None] = mapped_column(DECIMAL(4,1), nullable=True, comment="请假天数", server_default="0")
    overtime_hours: Mapped[Decimal | None] = mapped_column(DECIMAL(6,1), nullable=True, comment="加班时长（小时）", server_default="0")
    status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="状态：草稿/已确认/已审核", server_default="已确认")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


class ErpSalaryRecord(AuditColumns, ScopeColumns, ErpBase):
    """erp_salary_record — 员工薪资记录表（敏感：字段级脱敏 L3 重点对象）。"""

    __tablename__ = "erp_salary_record"
    __table_args__ = (
        UniqueConstraint("emp_code", "salary_month", name="uk_emp_month"),
        Index("idx_dept", "dept_code"),
        Index("idx_month", "salary_month"),
        Index("idx_scope", "scope_dept_code", "scope_wh_code", "scope_emp_code"),
        {"comment": "员工薪资记录表（敏感：字段级脱敏 L3 重点对象）"},
    )

    salary_no: Mapped[str] = mapped_column(String(32), nullable=False, comment="薪资单号")
    emp_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="人员编码")
    emp_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="人员姓名")
    dept_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属部门")
    salary_month: Mapped[str] = mapped_column(String(7), nullable=False, comment="薪资月份：YYYY-MM")
    base_salary: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="基本工资", server_default="0")
    performance_salary: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="绩效工资", server_default="0")
    allowance: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="补贴合计", server_default="0")
    overtime_fee: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="加班费", server_default="0")
    social_personal: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="社保个人部分", server_default="0")
    fund_personal: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="公积金个人部分", server_default="0")
    tax: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="个税", server_default="0")
    other_deduction: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="其他扣款", server_default="0")
    total_salary: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="应发工资", server_default="0")
    real_salary: Mapped[Decimal | None] = mapped_column(DECIMAL(12,2), nullable=True, comment="实发工资", server_default="0")
    status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="状态：已核算/已审核/已发放", server_default="已核算")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")


__all__ = ["ErpAttendanceRecord", "ErpSalaryRecord"]
