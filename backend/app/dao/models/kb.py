"""系统库知识库 / 双索引水位 ORM 模型（T3 · 剩余 18 表之 4 张）。

范围：sys_kb_document / sys_kb_document_version / sys_kb_chunk /
      sys_kb_index_watermark。
依据：database/01_schema_system.sql 行 255-356；docs/05 §3 DDL。

纪律：向量本体存 Milvus，本库只存切片元数据与双索引状态（R-22/R-23）；
content 用 LONGTEXT / TEXT 且无 DEFAULT（MySQL 1101 限制，E-04）。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, LONGTEXT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, SysBase


class SysKbDocument(AuditColumns, SysBase):
    """sys_kb_document — 知识库文档主表（01_schema 行 255-280）。"""

    __tablename__ = "sys_kb_document"
    __table_args__ = (
        UniqueConstraint("doc_id", name="uk_doc_id"),
        Index("idx_domain", "domain"),
        Index("idx_status", "index_status"),
        Index("idx_type", "doc_type"),
        {"comment": "知识库文档主表"},
    )

    doc_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, comment="R-08 域级隔离")
    doc_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size: Mapped[int | None] = mapped_column(BIGINT(), nullable=True, comment="字节")
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="溯源 FR-04")
    cur_version: Mapped[str] = mapped_column(String(32), nullable=False, default="V1.0")
    chunk_count: Mapped[int] = mapped_column(INTEGER, nullable=False, default=0)
    index_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    perm_domain: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)


class SysKbDocumentVersion(AuditColumns, SysBase):
    """sys_kb_document_version — 在线编辑版本（T-16，01_schema 行 282-301）。"""

    __tablename__ = "sys_kb_document_version"
    __table_args__ = (
        UniqueConstraint("doc_id", "version", name="uk_doc_version"),
        Index("idx_doc", "doc_id"),
        Index("idx_current", "is_current"),
        {"comment": "知识库文档版本表（T-16 在线编辑+版本对比）"},
    )

    doc_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str | None] = mapped_column(LONGTEXT, nullable=True, comment="版本正文")
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    editor: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_current: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    index_rebuilt: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysKbChunk(AuditColumns, SysBase):
    """sys_kb_chunk — 切片元数据（向量在 Milvus，01_schema 行 303-332）。"""

    __tablename__ = "sys_kb_chunk"
    __table_args__ = (
        UniqueConstraint("chunk_id", name="uk_chunk_id"),
        Index("idx_doc_version", "doc_id", "version"),
        Index("idx_domain", "domain"),
        Index("idx_hash", "content_hash"),
        Index("idx_b_status", "index_b_status"),
        {"comment": "知识库切片元数据表（向量存 Milvus；双索引入库状态）"},
    )

    chunk_id: Mapped[str] = mapped_column(String(64), nullable=False, comment="对齐 Milvus chunk_id")
    doc_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    chapter: Mapped[str | None] = mapped_column(String(255), nullable=True)
    seq_no: Mapped[int] = mapped_column(INTEGER, nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, comment="增量去重 R-27")
    token_count: Mapped[int | None] = mapped_column(INTEGER, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    index_a_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    index_b_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    index_a_at: Mapped[datetime | None] = mapped_column(nullable=True)
    index_b_at: Mapped[datetime | None] = mapped_column(nullable=True, comment="水位追平依据")
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysKbIndexWatermark(AuditColumns, SysBase):
    """sys_kb_index_watermark — 双索引水位（R-23 切换门禁，01_schema 行 334-356）。

    switch_allowed=1 的前置条件是 pending_count=0；门禁判定在 Service 层，
    模型只保证列与状态可持久化。
    """

    __tablename__ = "sys_kb_index_watermark"
    __table_args__ = (
        UniqueConstraint("domain", "index_slot", name="uk_domain_slot"),
        Index("idx_active", "is_active"),
        Index("idx_pending", "pending_count"),
        {"comment": "双索引水位表（R-23 切换门禁：B 未追平拒绝切换）"},
    )

    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    index_slot: Mapped[str] = mapped_column(String(2), nullable=False, comment="A云主 / B本地备")
    embedding_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    collection_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    watermark: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(nullable=True)
    pending_count: Mapped[int] = mapped_column(INTEGER, nullable=False, default=0)
    is_active: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    switch_allowed: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    last_switch_at: Mapped[datetime | None] = mapped_column(nullable=True)
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


__all__ = [
    "SysKbDocument",
    "SysKbDocumentVersion",
    "SysKbChunk",
    "SysKbIndexWatermark",
]
