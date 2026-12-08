"""ORM 地基（T3 第 1 份产出物）：双库声明基类 + engine/Session 工厂 + 通用字段 mixin。

设计依据：
- 09 §3.1 目录（dao/ 只 import contracts + core，不得 import services）；
- 09 §5.3 Repository 基类职责（两库两 engine、跨库无单事务、Session 由 Service 层 TxContext 管理）；
- 05 §2.3 A4/E-04/C-02 六通用字段、05 §2.5 A1 三维权限锚点；
- 08/09 受控变更：同步 engine + pymysql（R-30 已从 async 修订为同步）。

关键决策（Karpathy 简洁优先）：
- 两个 DeclarativeBase（SysBase / ErpBase）各自独立 metadata，物理分离（A1），
  杜绝单事务跨库；不需要跨库 join 时不产生任何耦合。
- engine / sessionmaker 延迟初始化（lru_cache + 首次调用才 get_settings()），
  本模块 import 不触发配置 fail-fast，也不建立任何连接；
  真连库时由 DI 容器（core/container.py，待建）调用工厂。
- 六字段与三维锚点用 mixin 复用，模型只声明业务列；mixin 列顺序与 DDL 末尾一致。
- 主键用 MySQL 方言 BIGINT(unsigned=True)，与 DDL `BIGINT UNSIGNED` 逐字对齐。
- Repository 不自行 commit（09 §5.3）；本模块只提供 Session 工厂，不封装事务上下文。
"""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from typing import Any

from sqlalchemy import DateTime, Integer, String, create_engine, func
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import get_settings


# ---------------------------------------------------------------------------
# 声明基类：双库各自独立 metadata（A1 物理分离，09 §5.3）
# ---------------------------------------------------------------------------


class SysBase(DeclarativeBase):
    """系统库（aierp_sys，22 张 sys_* 表）声明基类。"""

    pass


class ErpBase(DeclarativeBase):
    """ERP 库（aierp_erp，53 张 erp_* 表）声明基类。"""

    pass


# ---------------------------------------------------------------------------
# 通用字段 mixin（05 §2.3 A4/E-04/C-02：全 75 表统一 6 字段）
# ---------------------------------------------------------------------------


class AuditColumns:
    """六通用字段：id / creator / auditor / created_at / updated_at / is_deleted。

    列定义逐字对齐 DDL：
    - id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT
    - creator / auditor VARCHAR(32) DEFAULT NULL
    - created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    - updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    - is_deleted TINYINT NOT NULL DEFAULT 0

    注意：updated_at 用 onupdate=func.now()（ORM UPDATE 时生成 SQL 表达式），
    而非 server_onupdate（仅作用于 DDL），因本项目的库由 database/ 脚本建、不被 ORM 重建。
    """

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    creator: Mapped[str | None] = mapped_column(String(32), nullable=True)
    auditor: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    is_deleted: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, default=0, server_default="0"
    )


class ScopeColumns:
    """A1 三维数据权限锚点（05 §2.5）：组织 / 仓库 / 业务员，取交集。

    只用于 ERP 业务主表（21 张）与 sys_user_data_scope；明细表随主表过滤、不补锚点
    （E-02）。值来源：erp_department.dept_code / erp_warehouse.warehouse_code /
    erp_employee.emp_code。LLM 不接收、不输出、不参与判定（R-07）。
    """

    scope_dept_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    scope_wh_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    scope_emp_code: Mapped[str | None] = mapped_column(String(32), nullable=True)


# ---------------------------------------------------------------------------
# 双库 engine / Session 工厂（延迟初始化，09 §5.3）
# ---------------------------------------------------------------------------


def make_engine(dsn: str) -> Engine:
    """按 DSN 构造同步 engine（pymysql）。供测试注入内存库或独立 DSN。"""
    return create_engine(
        dsn,
        pool_pre_ping=True,   # 防 MySQL wait_timeout 断连
        pool_recycle=3600,    # 每小时回收连接
        pool_timeout=30,      # 取连接超时
        future=True,
    )


@lru_cache(maxsize=1)
def get_sys_engine() -> Engine:
    """系统库 engine 单例；首次调用才读配置（缺 .env 时 fail-fast）。"""
    return make_engine(get_settings().mysql_sys_dsn)


@lru_cache(maxsize=1)
def get_erp_engine() -> Engine:
    """ERP 库 engine 单例；与系统库物理分离，永不跨库单事务。"""
    return make_engine(get_settings().mysql_erp_dsn)


@lru_cache(maxsize=1)
def get_sys_session_factory() -> sessionmaker[Session]:
    """系统库 Session 工厂。Session 由 Service 层 TxContext 管理，此处不 commit。"""
    return sessionmaker(bind=get_sys_engine(), expire_on_commit=False, class_=Session)


@lru_cache(maxsize=1)
def get_erp_session_factory() -> sessionmaker[Session]:
    """ERP 库 Session 工厂。"""
    return sessionmaker(bind=get_erp_engine(), expire_on_commit=False, class_=Session)


def dispose_engines() -> None:
    """测试/关停时释放连接池；清空缓存使下次调用重建。"""
    get_sys_engine.cache_clear()
    get_erp_engine.cache_clear()
    get_sys_session_factory.cache_clear()
    get_erp_session_factory.cache_clear()


__all__: list[Any] = [
    "SysBase",
    "ErpBase",
    "AuditColumns",
    "ScopeColumns",
    "make_engine",
    "get_sys_engine",
    "get_erp_engine",
    "get_sys_session_factory",
    "get_erp_session_factory",
    "dispose_engines",
]
