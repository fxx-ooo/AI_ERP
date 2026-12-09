"""全局中间件（T5 第 5 份产出物 · 09 §11 / 08 §2.2）。

- TraceMiddleware：入口生成/透传 UUIDv4 trace_id，注入 contextvars，出口 reset；
- ExceptionMiddleware：捕获 AppError → {code,message,data,trace_id}；
  未知异常 → 7001 通用文案（不泄漏堆栈/SQL/路径），全程写审计（L5）；
- RateLimitMiddleware：分级限流（登录 5/min、对话 20/min、工具 30/min，U-16），超限 429。

限流用 Redis 计数（失败 fail-open 仅限流层——不可用时不阻断业务，但记录告警；
这与数据查询 fail-closed 不同：限流是防护增强，数据源是业务真相）。
"""
from __future__ import annotations

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.contracts.dto import AuditEvent
from app.contracts.errors import AppError, ErrorCode, InternalError, to_response
from app.core.config import get_settings
from app.core.logging import get_trace_id, new_trace_id, reset_trace_id, set_trace_id

log = logging.getLogger("aierp.middleware")

# 限流规则：路径前缀 → (每窗口上限, 窗口秒)。
_RATE_RULES = [
    ("/api/v1/auth/login", 5, 60),
    ("/api/v1/chat/messages", 20, 60),
    ("/api/v1/tools/", 30, 60),
]


class TraceMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        header = get_settings().trace_id_header
        incoming = request.headers.get(header)
        trace_id = incoming or new_trace_id()
        token = set_trace_id(trace_id)
        request.state.trace_id = trace_id
        started = time.monotonic()
        try:
            response = await call_next(request)
            response.headers[header] = trace_id
            return response
        finally:
            reset_trace_id(token)


class ExceptionMiddleware(BaseHTTPMiddleware):
    """统一异常封装 + L5 审计（审计走 best-effort，不阻断响应）。"""

    def __init__(self, app, audit_sink=None):
        super().__init__(app)
        self._audit_sink = audit_sink

    async def dispatch(self, request: Request, call_next):
        trace_id = getattr(request.state, "trace_id", "-")
        started = time.monotonic()
        try:
            return await call_next(request)
        except AppError as exc:
            await self._audit(request, exc.code, str(exc.message), trace_id, started)
            return JSONResponse(status_code=exc.http_status, content=to_response(exc, trace_id))
        except Exception as exc:
            log.exception("UNHANDLED_ERROR trace_id=%s", trace_id)
            inner = InternalError(details={"type": type(exc).__name__})
            await self._audit(request, inner.code, "internal_error", trace_id, started)
            return JSONResponse(status_code=500, content=to_response(inner, trace_id))

    async def _audit(self, request, code, message, trace_id, started):
        if self._audit_sink is None:
            return
        try:
            event = AuditEvent(
                event_type="api_error", action=f"{request.method} {request.url.path}",
                result="fail", deny_reason=f"code={code} {message}"[:255],
                response_ms=int((time.monotonic() - started) * 1000), trace_id=trace_id,
            )
            await self._audit_sink(event)
        except Exception:
            log.warning("AUDIT_SINK_FAILED trace_id=%s", trace_id)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        for prefix, limit, window in _RATE_RULES:
            if path.startswith(prefix):
                try:
                    from app.dao.repositories.cache import RedisCacheRepository
                    cache = RedisCacheRepository()
                    user = getattr(request.state, "principal", None)
                    key = f"{prefix}:{user.user_id if user else request.client.host if request.client else 'anon'}"
                    n = cache.incr_rate(key, window)
                    if n > limit:
                        return JSONResponse(status_code=429, content={
                            "code": 429, "message": "请求过于频繁，请稍后重试",
                            "data": None, "trace_id": getattr(request.state, "trace_id", "-"),
                        })
                except Exception:
                    log.warning("RATE_LIMIT_CACHE_UNAVAILABLE path=%s", path)  # fail-open
                break
        return await call_next(request)


__all__ = ["TraceMiddleware", "ExceptionMiddleware", "RateLimitMiddleware"]
