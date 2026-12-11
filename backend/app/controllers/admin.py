"""M02 用户/角色/权限/数据权限路由（08 M02）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from sqlalchemy import select

from app.contracts.dto import DataScope, PageQuery, Principal
from app.core.async_bridge import run_sync
from app.core.container import (
    build_admin_service, get_sys_session,
    make_perm_repo, make_role_repo, make_scope_repo, make_user_repo,
)
from app.core.deps import require_perm
from app.core.security import hash_password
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
    # 前端传 perm_codes（权限码），仓储按 perm_ids（主键）处理；这里解析兼容两种口径。
    raw = payload.get("perm_codes", payload.get("perm_ids", []))
    perm_repo = make_perm_repo(sys)
    ids = []
    for item in raw:
        if isinstance(item, int):
            ids.append(item)
            continue
        row = run_sync(lambda c=item: perm_repo.session.scalar(
            select(perm_repo.model).where(perm_repo.model.perm_code == c)
        ))
        if row:
            ids.append(row.id)
    codes = await build_admin_service(sys).set_role_permissions(role_id, ids)
    return ok({"perm_codes": codes})


@router.get("/roles/{role_id}/permissions")
async def get_role_perms(role_id: int,
                         principal: Principal = Depends(require_perm("perm:role:manage")),
                         sys=Depends(get_sys_session)):
    codes = await run_sync(make_role_repo(sys).perm_codes_of, role_id)
    return ok({"perm_codes": codes})


@router.get("/permissions")
async def list_permissions(page: PageQuery = Depends(),
                           principal: Principal = Depends(require_perm("perm:role:manage")),
                           sys=Depends(get_sys_session)):
    slice_ = await run_sync(make_perm_repo(sys).paginate, query=page)
    items = [{"id": r.id, "perm_code": r.perm_code, "perm_name": r.perm_name,
              "domain": r.domain or "", "perm_type": r.perm_type, "is_write": r.is_write}
             for r in slice_.items]
    return ok({"items": items, "total": slice_.total, "page": slice_.page,
               "page_size": slice_.page_size, "has_more": slice_.has_more})


@router.get("/posts")
async def list_posts(principal: Principal = Depends(require_perm("perm:user:manage")),
                     sys=Depends(get_sys_session)):
    from sqlalchemy import text
    rows = await run_sync(lambda: sys.execute(text(
        "SELECT post_code, post_name FROM sys_post WHERE is_deleted=0 ORDER BY post_code"
    )).mappings().all())
    return ok([{"post_code": r["post_code"], "post_name": r["post_name"] or r["post_code"]} for r in rows])


@router.get("/posts/{post_code}/tools")
async def post_tools(post_code: str, principal: Principal = Depends(require_perm("perm:user:manage")),
                     sys=Depends(get_sys_session)):
    """岗位默认可用工具清单（T-33）：sys_post_tool JOIN sys_tool_registry。"""
    from sqlalchemy import text
    rows = await run_sync(lambda: sys.execute(text(
        "SELECT t.tool_name, t.tool_name_cn, pt.is_default "
        "FROM sys_post_tool pt JOIN sys_tool_registry t ON t.id = pt.tool_id "
        "WHERE pt.post_code = :pc AND pt.is_deleted = 0 AND pt.status = 1 AND t.is_deleted = 0 "
        "ORDER BY t.tool_name"
    ), {"pc": post_code}).mappings().all())
    return ok({
        "post_code": post_code,
        "tool_names": [r["tool_name"] for r in rows],
        "tools": [{"tool_name": r["tool_name"], "tool_name_cn": r["tool_name_cn"],
                   "is_default": bool(r["is_default"])} for r in rows],
    })


@router.post("/users")
async def create_user(payload: dict,
                      principal: Principal = Depends(require_perm("perm:user:manage")),
                      sys=Depends(get_sys_session)):
    username = (payload.get("username") or "").strip()
    real_name = (payload.get("real_name") or "").strip()
    if not username or not real_name:
        from app.contracts.errors import ValidationError, ErrorCode
        raise ValidationError(ErrorCode.PARAM_INVALID)
    repo = make_user_repo(sys)
    if await run_sync(repo.get_by_username, username):
        from app.contracts.errors import ValidationError, ErrorCode
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"username": "exists"})
    user = await run_sync(repo.create_user, username, hash_password(payload.get("password") or "Aierp@2026"), payload)
    role_ids = payload.get("role_ids") or []
    if role_ids:
        await run_sync(repo.assign_roles, user.id, role_ids)
    return ok({"id": user.id, "username": user.username, "real_name": user.real_name})


@router.get("/data-scopes")
async def list_data_scopes(page: PageQuery = Depends(),
                           principal: Principal = Depends(require_perm("perm:scope:manage")),
                           sys=Depends(get_sys_session)):
    repo = make_scope_repo(sys)
    slice_ = await run_sync(repo.paginate, query=page)
    items = [{"id": r.id, "user_id": r.user_id, "business_type": r.business_type,
              "scope_dept_code": r.scope_dept_code, "scope_wh_code": r.scope_wh_code,
              "scope_emp_code": r.scope_emp_code, "scope_values": r.scope_values,
              "combine_rule": r.combine_rule, "source": r.source, "status": r.status}
             for r in slice_.items]
    return ok({"items": items, "total": slice_.total, "page": slice_.page,
               "page_size": slice_.page_size, "has_more": slice_.has_more})


@router.put("/data-scopes/{scope_id}")
async def update_data_scope(scope_id: int, payload: dict,
                            principal: Principal = Depends(require_perm("perm:scope:manage")),
                            sys=Depends(get_sys_session)):
    repo = make_scope_repo(sys)
    row = await run_sync(repo.get, scope_id)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    for key in ("scope_dept_code", "scope_wh_code", "scope_emp_code", "scope_values",
                "combine_rule", "business_type", "status"):
        if key in payload:
            setattr(row, key, payload[key])
    await run_sync(repo.update, row)
    await run_sync(repo.commit)
    return ok({"id": row.id, "updated": True})


@router.delete("/data-scopes/{scope_id}")
async def delete_data_scope(scope_id: int,
                            principal: Principal = Depends(require_perm("perm:scope:manage")),
                            sys=Depends(get_sys_session)):
    repo = make_scope_repo(sys)
    row = await run_sync(repo.get, scope_id)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    row.is_deleted = 1
    await run_sync(repo.update, row)
    await run_sync(repo.commit)
    return ok({"id": scope_id, "deleted": True})


@router.get("/roles")
async def list_roles(principal: Principal = Depends(require_perm("perm:role:manage")),
                     sys=Depends(get_sys_session)):
    rows = await build_admin_service(sys).list_roles()
    return ok([{"id": r.id, "role_code": r.role_code, "role_name": r.role_name} for r in rows.items])
