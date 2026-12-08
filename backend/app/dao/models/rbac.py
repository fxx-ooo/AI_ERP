"""系统库 RBAC / 工具注册 / 数据权限 ORM 模型（T3 · 剩余 18 表之 6 张）。

范围：sys_role_permission / sys_user_role / sys_post / sys_post_tool /
      sys_tool_registry / sys_user_data_scope。
依据：database/01_schema_system.sql 行 78-194；docs/05 §3 DDL。

纪律同 models/system.py：DDL 为唯一真源、零物理外键、六通用字段走 AuditColumns；
三维锚点走 ScopeColumns（A1，仅 sys_user_data_scope 在系统库使用）。
"""

from __future__ import annotations

from sqlalchemy import JSON, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, ScopeColumns, SysBase


class SysRolePermission(AuditColumns, SysBase):
    """sys_role_permission — 角色-权限点关联（01_schema 行 78-90）。"""

    __tablename__ = "sys_role_permission"
    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="uk_role_perm"),
        Index("idx_role", "role_id"),
        Index("idx_perm", "permission_id"),
        {"comment": "角色-权限点关联表"},
    )

    role_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    permission_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)


class SysUserRole(AuditColumns, SysBase):
    """sys_user_role — 用户-角色关联（01_schema 行 92-104）。"""

    __tablename__ = "sys_user_role"
    __table_args__ = (
        UniqueConstraint("user_id", "role_id", name="uk_user_role"),
        Index("idx_user", "user_id"),
        Index("idx_role", "role_id"),
        {"comment": "用户-角色关联表"},
    )

    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    role_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)


class SysPost(AuditColumns, SysBase):
    """sys_post — 岗位表，按岗位预置角色（T-06，01_schema 行 106-123）。"""

    __tablename__ = "sys_post"
    __table_args__ = (
        UniqueConstraint("post_code", name="uk_post_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_role", "role_code"),
        {"comment": "岗位表（按岗位预置角色 T-06）"},
    )

    post_code: Mapped[str] = mapped_column(String(32), nullable=False)
    post_name: Mapped[str] = mapped_column(String(64), nullable=False)
    dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    role_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    post_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysPostTool(AuditColumns, SysBase):
    """sys_post_tool — 岗位-工具默认映射（T-33，01_schema 行 125-140）。"""

    __tablename__ = "sys_post_tool"
    __table_args__ = (
        UniqueConstraint("post_code", "tool_id", name="uk_post_tool"),
        Index("idx_post", "post_code"),
        Index("idx_tool", "tool_id"),
        {"comment": "岗位-工具默认映射表（T-33）"},
    )

    post_code: Mapped[str] = mapped_column(String(32), nullable=False)
    tool_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    is_default: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=1, comment="1预置默认 0后台手工调整"
    )
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysToolRegistry(AuditColumns, SysBase):
    """sys_tool_registry — 工具注册表（一期 40 工具，01_schema 行 142-169）。

    param_schema 为 X-02 裁决的配置化参数白名单唯一载体；description 供 LLM
    意图路由读取，绝不含权限维度字段（R-07）。
    """

    __tablename__ = "sys_tool_registry"
    __table_args__ = (
        UniqueConstraint("tool_name", name="uk_tool_name"),
        Index("idx_domain", "domain"),
        Index("idx_category", "tool_category"),
        Index("idx_perm", "perm_code"),
        Index("idx_phase", "phase"),
        {"comment": "工具注册表（一期 40 工具）"},
    )

    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_name_cn: Mapped[str] = mapped_column(String(128), nullable=False)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    tool_category: Mapped[str] = mapped_column(
        String(16), nullable=False, default="read", comment="read只读 / write写操作（FR-16）"
    )
    perm_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    param_schema: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    erp_api: Mapped[str | None] = mapped_column(String(255), nullable=True)
    jump_template: Mapped[str | None] = mapped_column(String(255), nullable=True)
    require_confirm: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    require_approval: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    allow_reversal: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=0)
    phase: Mapped[str] = mapped_column(String(8), nullable=False, default="P1")
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysUserDataScope(AuditColumns, ScopeColumns, SysBase):
    """sys_user_data_scope — 用户三维数据权限（FR-10 / T-23，01_schema 行 171-194）。

    三维锚点来自 ScopeColumns；scope_values 承载同维度多值（与三列互补）。
    NULL 维度=不限制（A3）；组合规则固定取交集（T-23）。
    """

    __tablename__ = "sys_user_data_scope"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "business_type",
            "scope_dept_code",
            "scope_wh_code",
            "scope_emp_code",
            name="uk_user_biz",
        ),
        Index("idx_user", "user_id"),
        Index("idx_dept", "scope_dept_code"),
        Index("idx_wh", "scope_wh_code"),
        Index("idx_emp", "scope_emp_code"),
        {"comment": "用户三维数据权限表（FR-10 / T-23 取交集 / T-25 后台配置）"},
    )

    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    business_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="all", comment="all=全局默认范围"
    )
    scope_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    combine_rule: Mapped[str] = mapped_column(
        String(16), nullable=False, default="intersect", comment="intersect取交集（T-23）"
    )
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, default="seed", comment="seed种子预置 / admin后台配置"
    )
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


__all__ = [
    "SysRolePermission",
    "SysUserRole",
    "SysPost",
    "SysPostTool",
    "SysToolRegistry",
    "SysUserDataScope",
]
