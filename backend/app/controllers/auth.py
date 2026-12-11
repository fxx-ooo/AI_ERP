"""M01 认证与账号路由（08 M01）。Controller 薄层：参数校验 + 调 Service + 组装响应。

只依赖 contracts + core（不 import dao / *Impl，dep_check 铁律）。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Request

from app.contracts.dto import Principal, ResetReceipt, TokenPair, UserVO
from app.core.container import (
    build_auth_service, build_captcha, get_sys_session,
    make_session_repo, make_user_repo,
)
from app.core.deps import current_principal, require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/auth", tags=["M01-认证"])


def _ok(data):
    return ok(data)


@router.post("/captcha")
async def captcha(sys=Depends(get_sys_session)):
    token, image = build_captcha()
    return _ok({"captcha_id": token, "image": image})


@router.get("/captcha")
async def captcha_get(sys=Depends(get_sys_session)):
    """前端刷新验证码走 GET（08 契约），与 POST 同源同行为。"""
    token, image = build_captcha()
    return _ok({"captcha_id": token, "image": image, "expire_in": 300})


@router.post("/login/demo")
async def login_demo(payload: dict, sys=Depends(get_sys_session)):
    """演示账号一键进入（前端「快速体验」白名单，免密码/验证码）。"""
    pair: TokenPair = await build_auth_service(sys).demo_login(payload.get("username", ""))
    return _ok(pair.model_dump())


@router.post("/register")
async def register(payload: dict, sys=Depends(get_sys_session)):
    """M01-01 用户注册（免审批）：最小化实现，用户名/密码校验后建用户。"""
    from app.core.security import hash_password
    from app.contracts.errors import ValidationError, ErrorCode
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""
    if not username or len(password) < 8:
        raise ValidationError(ErrorCode.PARAM_INVALID)
    from app.core.container import make_user_repo
    repo = make_user_repo(sys)
    if repo.get_by_username(username):
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"username": "exists"})
    user = repo.create_user(username, hash_password(password), payload)
    return _ok({"id": user.id, "username": user.username})


@router.post("/login")
async def login(payload: dict, request: Request, sys=Depends(get_sys_session)):
    auth = build_auth_service(sys)
    pair: TokenPair = await auth.login(
        payload.get("username", ""), payload.get("password", ""),
        payload.get("captcha"), payload.get("captcha_id", ""),
    )
    return _ok(pair.model_dump())


@router.post("/logout")
async def logout(principal: Principal = Depends(current_principal), sys=Depends(get_sys_session)):
    await build_auth_service(sys).logout(principal)
    return _ok(None)


@router.post("/password/change")
async def change_password(payload: dict, principal: Principal = Depends(current_principal),
                          sys=Depends(get_sys_session)):
    await build_auth_service(sys).change_password(
        principal, payload.get("old_password", ""), payload.get("new_password", "")
    )
    return _ok({"changed": True})


@router.post("/password/reset")
async def reset_password(payload: dict, principal: Principal = Depends(require_perm("perm:user:reset")),
                         sys=Depends(get_sys_session)):
    receipt: ResetReceipt = await build_auth_service(sys).reset_password(
        principal, int(payload.get("user_id", 0)), payload.get("channel", "offline")
    )
    return _ok(receipt.model_dump())


@router.post("/users/{user_id}/unlock")
async def unlock(user_id: int, principal: Principal = Depends(require_perm("perm:user:unlock")),
                 sys=Depends(get_sys_session)):
    from app.contracts.errors import NotFoundError, ErrorCode
    repo = make_user_repo(sys)
    user = repo.get(user_id)
    if not user:
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    repo.reset_fail_count(user_id)
    return _ok({"unlocked": True})


@router.get("/me")
async def me(principal: Principal = Depends(current_principal), sys=Depends(get_sys_session)):
    vo: UserVO = await build_auth_service(sys).me(principal)
    data = vo.model_dump()
    data["has_data_scope"] = principal.role_codes is not None  # U-21 布尔摘要，不泄漏编码
    return _ok(data)


@router.get("/sessions")
async def sessions(principal: Principal = Depends(current_principal), sys=Depends(get_sys_session)):
    repo = make_session_repo(sys)
    rows = repo.list_active(principal.user_id)
    return _ok([{"session_id": r.jti, "login_at": r.login_at.isoformat() if r.login_at else None} for r in rows])


@router.delete("/sessions/{session_id}")
async def revoke_session(session_id: str, principal: Principal = Depends(current_principal),
                         sys=Depends(get_sys_session)):
    make_session_repo(sys).terminate(session_id, "force")
    return _ok({"revoked": True})
