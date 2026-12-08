"""系统库反馈 / 敏感词 / 运行时配置 ORM 模型（T3 · 剩余 18 表之 3 张）。

范围：sys_user_feedback / sys_sensitive_word / sys_runtime_config。
依据：database/01_schema_system.sql 行 472-529；docs/05 §3 DDL。

注意：is_secret=1 的配置值走环境变量，本表只存引用键、不存明文（05 §3）。
"""

from __future__ import annotations

from sqlalchemy import Index, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, SysBase


class SysUserFeedback(AuditColumns, SysBase):
    """sys_user_feedback — 回答正误标记（01_schema 行 472-492）。"""

    __tablename__ = "sys_user_feedback"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uk_message_user"),
        Index("idx_user", "user_id"),
        Index("idx_correct", "is_correct"),
        Index("idx_created", "created_at"),
        {"comment": "用户反馈表（回答正误标记，支持优化迭代）"},
    )

    message_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    question: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    answer_summary: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_correct: Mapped[int | None] = mapped_column(TINYINT(unsigned=True), nullable=True)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    handled: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    handle_remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysSensitiveWord(AuditColumns, SysBase):
    """sys_sensitive_word — 闲聊敏感词（T-18 关键词拦截+拒答）。"""

    __tablename__ = "sys_sensitive_word"
    __table_args__ = (
        UniqueConstraint("word", name="uk_word"),
        Index("idx_enabled", "enabled"),
        Index("idx_category", "category"),
        {"comment": "闲聊敏感词表（T-18 关键词拦截+拒答）"},
    )

    word: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    match_type: Mapped[str] = mapped_column(String(16), nullable=False, default="contains")
    action: Mapped[str] = mapped_column(
        String(16), nullable=False, default="refuse", comment="refuse / replace / log"
    )
    enabled: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysRuntimeConfig(AuditColumns, SysBase):
    """sys_runtime_config — 运行时配置（X-06 单一开关驱动）。

    is_secret=1 时 cfg_value 只存环境变量引用键，明文由 core/config.py 读取环境，
    绝不落库（05 §3 / 09 §6）。
    """

    __tablename__ = "sys_runtime_config"
    __table_args__ = (
        UniqueConstraint("cfg_key", name="uk_cfg_key"),
        Index("idx_group", "cfg_group"),
        {"comment": "运行时配置表（单一开关驱动：激活索引/LLM/Embedding/缓存/跳转）"},
    )

    cfg_key: Mapped[str] = mapped_column(String(64), nullable=False)
    cfg_value: Mapped[str] = mapped_column(String(1000), nullable=False)
    cfg_group: Mapped[str] = mapped_column(String(32), nullable=False)
    value_type: Mapped[str] = mapped_column(String(16), nullable=False, default="string")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_secret: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=0, comment="1=值走环境变量，本表只存引用键"
    )
    updated_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


__all__ = ["SysUserFeedback", "SysSensitiveWord", "SysRuntimeConfig"]
