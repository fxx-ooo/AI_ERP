"""系统库写操作状态机 / 幂等 ORM 模型（T3 · 剩余 18 表之 4 张）。

范围：sys_write_request / sys_write_approval / sys_write_reversal /
      sys_idempotency_key。
依据：database/01_schema_system.sql 行 358-470；docs/05 §3 DDL；09 §10.5。

纪律：payload / preview / 快照均为 JSON 且无 DEFAULT（MySQL 1101，E-04）；
状态机迁移由 Service 层 TxContext 驱动，模型不含任何状态校验逻辑。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Index, JSON, String, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, SysBase


class SysWriteRequest(AuditColumns, SysBase):
    """sys_write_request — 写操作申请单（预览→确认→审批→执行→可撤销）。"""

    __tablename__ = "sys_write_request"
    __table_args__ = (
        UniqueConstraint("req_no", name="uk_req_no"),
        UniqueConstraint("idem_key", name="uk_idem_key"),
        Index("idx_user", "user_id"),
        Index("idx_tool", "tool_name"),
        Index("idx_status", "status"),
        Index("idx_expire", "confirm_expire_at"),
        Index("idx_bill", "erp_bill_no"),
        Index("idx_created", "created_at"),
        {"comment": "写操作申请单（预览→确认→审批→执行→可撤销 状态机）"},
    )

    req_no: Mapped[str] = mapped_column(String(32), nullable=False)
    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[dict] = mapped_column(
        JSON, nullable=False, comment="L1 白名单后的纯业务参数，绝不含 scope_*（R-07）"
    )
    preview: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    preview_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="preview")
    confirm_at: Mapped[datetime | None] = mapped_column(nullable=True)
    confirm_expire_at: Mapped[datetime | None] = mapped_column(nullable=True, comment="T-32 10 分钟")
    approved_at: Mapped[datetime | None] = mapped_column(nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    erp_bill_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exec_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    fail_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    idem_key: Mapped[str] = mapped_column(String(64), nullable=False)
    tx_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retry_count: Mapped[int] = mapped_column(INTEGER, nullable=False, default=0)
    perm_snapshot: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="仅审计留痕，L2 判定以服务端实时读取为准"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)


class SysWriteApproval(AuditColumns, SysBase):
    """sys_write_approval — 审批记录（T-29 一期自批 + ERP 审批流预留）。"""

    __tablename__ = "sys_write_approval"
    __table_args__ = (
        Index("idx_req", "req_id"),
        Index("idx_req_no", "req_no"),
        Index("idx_approver", "approver_id"),
        Index("idx_result", "result"),
        {"comment": "写操作审批记录（T-29 一期自批 + 预留 ERP 审批接口）"},
    )

    req_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    req_no: Mapped[str] = mapped_column(String(32), nullable=False)
    approver_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    approver_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approval_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="self")
    result: Mapped[str] = mapped_column(String(16), nullable=False, comment="approved / rejected")
    opinion: Mapped[str | None] = mapped_column(String(500), nullable=True)
    approved_at: Mapped[datetime] = mapped_column(nullable=False, server_default=func.now())
    erp_approval_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    erp_callback_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysWriteReversal(AuditColumns, SysBase):
    """sys_write_reversal — 撤销 / 冲销记录（T-31 用户自助撤销）。"""

    __tablename__ = "sys_write_reversal"
    __table_args__ = (
        UniqueConstraint("req_id", name="uk_req_reversal"),
        Index("idx_req_no", "req_no"),
        Index("idx_operator", "operator_id"),
        Index("idx_status", "reversal_status"),
        {"comment": "写操作撤销/冲销记录（T-31 用户自助撤销）"},
    )

    req_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    req_no: Mapped[str] = mapped_column(String(32), nullable=False)
    reversal_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="cancel", comment="cancel撤销 / reverse冲销"
    )
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    operator_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    original_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reverse_bill_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reversal_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    fail_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysIdempotencyKey(AuditColumns, SysBase):
    """sys_idempotency_key — 幂等键持久化兜底（Redis 为主，FR-17 / R-37）。"""

    __tablename__ = "sys_idempotency_key"
    __table_args__ = (
        UniqueConstraint("idem_key", name="uk_idem_key"),
        Index("idx_user", "user_id"),
        Index("idx_expire", "expire_at"),
        Index("idx_status", "status"),
        {"comment": "写操作幂等键表（Redis 为主，MySQL 持久化兜底）"},
    )

    idem_key: Mapped[str] = mapped_column(String(64), nullable=False)
    req_id: Mapped[int | None] = mapped_column(BIGINT(unsigned=True), nullable=True)
    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="in_progress")
    expire_at: Mapped[datetime] = mapped_column(nullable=False)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


__all__ = [
    "SysWriteRequest",
    "SysWriteApproval",
    "SysWriteReversal",
    "SysIdempotencyKey",
]
