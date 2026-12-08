"""系统库核心 ORM 模型（T3 第 2 份产出物 · 首批 4 张 sys_* 表）。

范围：sys_user / sys_role / sys_permission / sys_login_session。
依据：database/01_schema_system.sql 行 7-76、196-218；05 §3 DDL。
逐字对齐列定义、默认值、唯一约束与索引；六通用字段来自 AuditColumns mixin。

纪律：
- 表结构以 DDL 为唯一真源，本文件不新增/删减任何列；
- 金额/枚举/布尔口径遵循 05 §2.2：枚举用 VARCHAR、布尔用 TINYINT、无物理外键；
- 明文密码绝不入库（pwd_hash 只存散列）；
- 模型不 import services/controllers（09 §3.1 包边界）。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Index, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.dao.database import AuditColumns, SysBase


class SysUser(AuditColumns, SysBase):
    """sys_user — 系统用户表（01_schema 行 7-38）。"""

    __tablename__ = "sys_user"
    __table_args__ = (
        UniqueConstraint("username", name="uk_username"),
        Index("idx_emp", "emp_code"),
        Index("idx_dept", "dept_code"),
        Index("idx_post", "post_code"),
        Index("idx_status", "status"),
        Index("idx_lock", "lock_until"),
        {"comment": "系统用户表"},
    )

    username: Mapped[str] = mapped_column(String(64), nullable=False, comment="登录账号（唯一）")
    pwd_hash: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="密码散列（bcrypt/argon2；明文密码绝不入库）"
    )
    real_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    emp_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="erp_employee.emp_code")
    dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    post_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    token_version: Mapped[int] = mapped_column(INTEGER, nullable=False, default=1, comment="JWT 版本号，改密/重置 +1")
    fail_count: Mapped[int] = mapped_column(INTEGER, nullable=False, default=0, comment="连续登录失败次数")
    lock_until: Mapped[datetime | None] = mapped_column(nullable=True, comment="锁定截止时间")
    pwd_updated_at: Mapped[datetime | None] = mapped_column(nullable=True)
    must_change_pwd: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=0, comment="强制下次登录改密 1/0"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(nullable=True)
    last_login_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=1, comment="1正常 2锁定 0停用"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysRole(AuditColumns, SysBase):
    """sys_role — 系统角色表（01_schema 行 40-57）。"""

    __tablename__ = "sys_role"
    __table_args__ = (
        UniqueConstraint("role_code", name="uk_role_code"),
        Index("idx_post", "post_code"),
        Index("idx_status", "status"),
        {"comment": "系统角色表"},
    )

    role_code: Mapped[str] = mapped_column(String(32), nullable=False)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    post_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_builtin: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=0, comment="1预置（不可删） 0自定义"
    )
    data_scope_level: Mapped[str] = mapped_column(
        String(16), nullable=False, default="本人", comment="组织层级辅助范围（R-13 降级为辅助）"
    )
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysPermission(AuditColumns, SysBase):
    """sys_permission — 功能权限点表（01_schema 行 59-76）。"""

    __tablename__ = "sys_permission"
    __table_args__ = (
        UniqueConstraint("perm_code", name="uk_perm_code"),
        Index("idx_tool", "tool_name"),
        Index("idx_domain", "domain"),
        {"comment": "功能权限点表"},
    )

    perm_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="如 tool.query_inventory")
    perm_name: Mapped[str] = mapped_column(String(128), nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(32), nullable=True)
    perm_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="tool", comment="tool工具 / menu菜单 / api接口"
    )
    is_write: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=0, comment="是否写操作权限（FR-16）"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SysLoginSession(AuditColumns, SysBase):
    """sys_login_session — 登录会话元数据表（01_schema 行 196-218）。"""

    __tablename__ = "sys_login_session"
    __table_args__ = (
        UniqueConstraint("jti", name="uk_jti"),
        Index("idx_user", "user_id"),
        Index("idx_expire", "expire_at"),
        Index("idx_status", "status"),
        {"comment": "登录会话元数据表（R-32 / T-10 / T-11）"},
    )

    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    jti: Mapped[str] = mapped_column(String(64), nullable=False, comment="JWT ID")
    token_version: Mapped[int] = mapped_column(INTEGER, nullable=False, comment="签发时 token_version 快照")
    login_at: Mapped[datetime] = mapped_column(nullable=False)
    expire_at: Mapped[datetime] = mapped_column(nullable=False)
    logout_at: Mapped[datetime | None] = mapped_column(nullable=True)
    login_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="logout/timeout/pwd_change/force/lock"
    )
    status: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False, default=1, comment="1有效 0已终止")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)


__all__ = ["SysUser", "SysRole", "SysPermission", "SysLoginSession"]
