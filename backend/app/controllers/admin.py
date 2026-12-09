"""M02 用户/角色/权限/数据权限路由（08 M02）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.contracts.dto import DataScope, PageQuery, Principal
from app.core.container import build_admin_service, get_sys_session
from app.core.deps import require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/admin", tags=["M02-管理"])


@router.get("/users")
async def list_users(page: PageQuery = Depends(), principal: Principal = Depends(require_perm("perm:user:manage")),
                     sys=Depends(get_sys_session)):
    result = await build_admin_service(sys).list_users(principal, page)
    return ok(result.model_dump())


@router.post("/data-scopes")
async def save_data_scope(payload: dict, principal: Principal = Depends(require_perm("perm:scope:manage")),
                          sys=Depends(get_sys_session)):
    scope = DataScope(
        business_type=payload.get("business_type", "all"),
        scope_dept_code=payload.get("scope_dept_code"), scope_wh_code=payload.get("scope_wh_code"),
        scope_emp_code=payload.get("scope_emp_code"), scope_values=payload.get("scope_values"),
        combine_rule=payload.get("combine_rule", "intersect"),
    )
    vo = await build_admin_service(sys).save_data_scope(principal, scope, int(payload.get("user_id", 0)))
    return ok(vo.model_dump())


@router.post("/users/{user_id}/roles")
async def assign_roles(user_id: int, payload: dict,
                       principal: Principal = Depends(require_perm("perm:user:manage")),
                       sys=Depends(get_sys_session)):
    roles = await build_admin_service(sys).assign_roles(user_id, payload.get("role_ids", []))
    return ok({"roles": roles})


@router.put("/roles/{role_id}/permissions")
async def set_role_perms(role_id: int, payload: dict,
                         principal: Principal = Depends(require_perm("perm:role:manage")),
                         sys=Depends(get_sys_session)):
    codes = await build_admin_service(sys).set_role_permissions(role_id, payload.get("perm_ids", []))
    return ok({"perm_codes": codes})


@router.get("/roles")
async def list_roles(principal: Principal = Depends(require_perm("perm:role:manage")),
                     sys=Depends(get_sys_session)):
    rows = await build_admin_service(sys).list_roles()
    return ok([{"id": r.id, "role_code": r.role_code, "role_name": r.role_name} for r in rows.items])
