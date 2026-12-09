"""Controller 鉴权依赖（08 §2.3 / R-07）。

current_principal：从 Authorization: Bearer <jwt> 解析 Principal；
功能权限校验：require_perm(code) 生成 Depends，越权抛 2001（不告警仅留痕 T-27）。
Principal 只向下传递，绝不进 Prompt/SSE/前端响应（除 /auth/me 的脱敏 VO）。
"""
from __future__ import annotations

from fastapi import Depends, Header, Request

from app.contracts.dto import Principal
from app.contracts.errors import AuthError, ErrorCode, PermissionError as BizPermissionError
from app.core.config import get_settings
from app.core.container import build_auth_service


async def current_principal(
    request: Request,
    authorization: str | None = Header(default=None),
    sys_session=Depends(__import__("app.core.container", fromlist=["get_sys_session"]).get_sys_session),
) -> Principal:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError(ErrorCode.NOT_AUTHENTICATED)
    token = authorization.split(" ", 1)[1].strip()
    auth = build_auth_service(sys_session)
    principal = await auth.validate_token(token)
    principal.trace_id = getattr(request.state, "trace_id", "-")
    request.state.principal = principal
    return principal


def require_perm(required: str):
    async def _check(principal: Principal = Depends(current_principal)) -> Principal:
        if required and required not in (principal.perm_codes or []):
            raise BizPermissionError(ErrorCode.NO_FUNCTION_PERMISSION, details={"required": required})
        return principal
    return _check


__all__ = ["current_principal", "require_perm"]
