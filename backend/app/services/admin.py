"""管理后台服务（T6 · 08 M02，IAdminService 实现）：用户/角色/权限/数据权限配置。

- save_data_scope：T-25 后台配置三维范围，写入 sys_user_data_scope；
- list_users：分页；功能权限由 Controller 层校验（perm:user:manage）。
- 只依赖 contracts + core，不 import dao。
"""
from __future__ import annotations

from app.contracts.dto import DataScope, DataScopeVO, Page, PageQuery, Principal, UserVO
from app.contracts.errors import NotFoundError, ErrorCode, ValidationError
from app.contracts.protocols import IAdminService
from app.core.async_bridge import run_sync
from app.core.mappers import user_vo


class AdminService(IAdminService):
    def __init__(self, user_repo, role_repo, perm_repo, scope_repo) -> None:
        self._users = user_repo
        self._roles = role_repo
        self._perms = perm_repo
        self._scopes = scope_repo

    async def save_data_scope(self, admin: Principal, scope: DataScope, user_id: int = 0) -> DataScopeVO:
        def _do():
            user = self._users.get(user_id)
            if not user:
                raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"user_id": user_id})
            if scope.combine_rule != "intersect":
                raise ValidationError(ErrorCode.PARAM_INVALID, details={"combine_rule": "only intersect"})
            row = self._scopes.save_scope(user_id, scope.business_type, scope)
            return DataScopeVO(
                id=row.id, user_id=row.user_id, business_type=row.business_type,
                scope_dept_code=row.scope_dept_code, scope_wh_code=row.scope_wh_code,
                scope_emp_code=row.scope_emp_code, scope_values=row.scope_values,
                combine_rule=row.combine_rule, source=row.source, status=row.status,
            )
        return await run_sync(_do)

    async def list_users(self, admin: Principal, page: PageQuery) -> Page[UserVO]:
        def _do():
            slice_ = self._users.paginate(query=page)
            return Page[UserVO](
                items=[user_vo(r) for r in slice_.items], total=slice_.total,
                page=slice_.page, page_size=slice_.page_size, has_more=slice_.has_more,
            )
        return await run_sync(_do)

    async def list_roles(self, domain: str | None = None):
        def _do():
            return self._roles.paginate()
        return await run_sync(_do)

    async def assign_roles(self, user_id: int, role_ids: list[int]):
        """覆盖式分配角色（M02-11）。"""
        return await run_sync(self._users.assign_roles, user_id, role_ids)

    async def set_role_permissions(self, role_id: int, perm_ids: list[int]):
        def _do():
            self._roles.set_permissions(role_id, perm_ids)
            return self._roles.perm_codes_of(role_id)
        return await run_sync(_do)


__all__ = ["AdminService"]
