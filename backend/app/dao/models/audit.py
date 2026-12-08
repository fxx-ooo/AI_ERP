"""系统库全链路审计日志 ORM 模型（T3 · 剩余 18 表之 1 张）。

范围：sys_audit_log。依据：database/01_schema_system.sql 行 220-253；docs/05 §3。
09 §6 L5：审计写入失败必须告警且不静默吞掉——由 Service/中间件负责，模型只映射表。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Index, String, func
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, SysBase


class SysAuditLog(AuditColumns, SysBase):
    """sys_audit_log — 全链路审计（FR-11 / T-17 保留 1 年 / T-27 越权留痕）。"""

    __tablename__ = "sys_audit_log"
    __table_args__ = (
        Index("idx_user", "user_id"),
        Index("idx_event_type", "event_type"),
        Index("idx_event_time", "event_time"),
        Index("idx_result", "result"),
        Index("idx_tool", "tool_name"),
        Index("idx_trace", "trace_id"),
        Index("idx_target", "target_type", "target_id"),
        {"comment": "全链路审计日志表（FR-11 / T-17 保留1年 / T-27 越权留痕）"},
    )

    user_id: Mapped[int | None] = mapped_column(BIGINT(unsigned=True), nullable=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作账号快照")
    session_id: Mapped[int | None] = mapped_column(BIGINT(unsigned=True), nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_summary: Mapped[str | None] = mapped_column(
        String(1000), nullable=True, comment="请求摘要（敏感字段脱敏）"
    )
    result: Mapped[str] = mapped_column(String(16), nullable=False, default="success")
    deny_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    perm_layer: Mapped[str | None] = mapped_column(
        String(8), nullable=True, comment="兜底层 L1/L2/L3/L4/L5（R-07）"
    )
    response_ms: Mapped[int | None] = mapped_column(INTEGER, nullable=True)
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_time: Mapped[datetime] = mapped_column(
        nullable=False, server_default=func.now(), comment="事件时间"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)


__all__ = ["SysAuditLog"]
