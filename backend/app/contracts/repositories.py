"""同构仓储抽象（09 §4.3 尾注：IUserRepository/IRoleRepository/... 方法同构）。

文档明确这些仓储 get/list/insert/update/soft_delete 同构、T3 按 DDL 逐表生成。
本模块把它们收敛为一个通用 ICrudRepository[T] + 若干领域扩展 Protocol，
供 Service 层依赖倒置（Service 只 import contracts，不 import dao 实现）。

与 protocols.py 的关系：protocols.py 是 09 §4.1~4.3 已确认签名的逐行映射、不可改动；
本模块是尾注授权的"T3 逐表生成"部分，新增不冲突。

红线：所有方法 sync（R-30 同步 Session），async 适配由 core/async_bridge.py 负责；
返回 ORM 实体仅在 DAO 内部，Service 通过 mapper 转 DTO，实体不穿透契约层。
"""
from __future__ import annotations

from typing import Any, Generic, Protocol, TypeVar

from app.contracts.dto import DataScope, PageQuery

T = TypeVar("T")
T_co = TypeVar("T_co", covariant=True)


class ICrudRepository(Protocol, Generic[T]):
    """通用 CRUD（对应 BaseRepository 的 get/paginate/insert/update/soft_delete）。"""

    def get(self, entity_id: int, include_deleted: bool = False) -> T | None: ...

    def paginate(
        self,
        filters: dict[str, Any] | None = None,
        query: PageQuery | None = None,
    ) -> Any: ...  # -> PageSlice（DAO 内部类型，Service 不透明消费）

    def insert(self, entity: T, *, actor: str | None = None) -> T: ...

    def update(self, entity: T, *, actor: str | None = None) -> T: ...

    def soft_delete(self, entity: T, *, actor: str | None = None) -> T: ...


class IUserRepository(ICrudRepository[Any], Protocol):
    def get_by_username(self, username: str) -> Any | None: ...

    def roles_of(self, user_id: int) -> list[str]: ...

    def perm_codes_of(self, user_id: int) -> list[str]: ...

    def bump_token_version(self, user_id: int) -> None: ...

    def record_login(self, user_id: int, *, ip: str | None, ua: str | None) -> None: ...

    def reset_fail_count(self, user_id: int) -> None: ...

    def incr_fail_count(self, user_id: int) -> tuple[int, Any | None]: ...


class IRoleRepository(ICrudRepository[Any], Protocol):
    def get_by_code(self, role_code: str) -> Any | None: ...

    def perm_codes_of(self, role_id: int) -> list[str]: ...

    def set_permissions(self, role_id: int, perm_ids: list[int]) -> None: ...

    def users_of(self, role_id: int) -> int: ...


class IPermissionRepository(ICrudRepository[Any], Protocol):
    def list_by_codes(self, codes: list[str]) -> list[Any]: ...


class IDataScopeRepository(ICrudRepository[Any], Protocol):
    def resolve(self, user_id: int, business_type: str) -> DataScope | None: ...

    def save_scope(self, user_id: int, business_type: str, scope: DataScope) -> Any: ...


class ISessionRepository(ICrudRepository[Any], Protocol):
    def create(self, user_id: int, jti: str, token_version: int,
               expire_at: Any, *, ip: str | None, ua: str | None) -> Any: ...

    def get_by_jti(self, jti: str) -> Any | None: ...

    def terminate(self, jti: str, reason: str) -> None: ...

    def terminate_all(self, user_id: int, reason: str) -> None: ...

    def list_active(self, user_id: int) -> list[Any]: ...


class IToolRepository(ICrudRepository[Any], Protocol):
    def get_by_name(self, tool_name: str) -> Any | None: ...

    def list_enabled(self, domain: str | None = None) -> list[Any]: ...


class IAuditRepository(ICrudRepository[Any], Protocol):
    def append(self, event: Any) -> None: ...


class IKbRepository(ICrudRepository[Any], Protocol):
    def get_by_doc_id(self, doc_id: str) -> Any | None: ...

    def list_chunks(self, doc_id: str, version: str) -> list[Any]: ...

    def save_chunks(self, chunks: list[Any]) -> None: ...

    def latest_version(self, doc_id: str) -> str | None: ...


class IWatermarkRepository(ICrudRepository[Any], Protocol):
    def get(self, domain: str, slot: str) -> Any | None: ...

    def upsert(self, domain: str, slot: str, **fields: Any) -> Any: ...

    def list_all(self) -> list[Any]: ...


class IConfigRepository(ICrudRepository[Any], Protocol):
    def get_by_key(self, cfg_key: str) -> Any | None: ...

    def list_sensitive_words(self, enabled_only: bool = True) -> list[Any]: ...


class IFeedbackRepository(ICrudRepository[Any], Protocol):
    def save(self, message_id: str, user_id: int, **fields: Any) -> Any: ...


__all__ = [
    "ICrudRepository", "IUserRepository", "IRoleRepository", "IPermissionRepository",
    "IDataScopeRepository", "ISessionRepository", "IToolRepository", "IAuditRepository",
    "IKbRepository", "IWatermarkRepository", "IConfigRepository", "IFeedbackRepository",
]
