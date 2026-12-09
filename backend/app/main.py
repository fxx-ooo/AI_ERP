"""FastAPI 应用入口（T5 · 阶段⑤ 后端服务）。

- 注册 M01~M13 路由；
- 中间件顺序：Trace（最外）→ RateLimit → Exception（最内，捕获业务异常）；
  注意 Starlette add_middleware 后加的先执行，故按 Exception→RateLimit→Trace 添加；
- 启动时配置 fail-fast（get_settings），但不建立 DB/Redis/Milvus 连接（延迟到调用）；
- 提供 /health 与 OpenAPI（M12-05 自动生成）。
"""
from __future__ import annotations

import logging

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import ExceptionMiddleware, RateLimitMiddleware, TraceMiddleware

logger = logging.getLogger("aierp.main")


def create_app() -> FastAPI:
    settings = get_settings()  # fail-fast：缺配置立即报错，不静默降级
    configure_logging(settings.log_level)

    app = FastAPI(
        title="制造企业 ERP 业务智能 Agent 平台",
        version="1.0.0",
        description="RAG 问答 + ERP 只读查询 + 写操作状态机 + 三维数据权限",
        docs_url="/docs", openapi_url="/openapi.json",
    )

    # 中间件：后加的先执行 → Trace 最外层，Exception 最内层。
    app.add_middleware(ExceptionMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(TraceMiddleware)

    # 路由（M01~M13）。
    from app.controllers import (
        admin, audit, auth, chat, erp, erp_sim, index, kb, meta, tools, write,
    )
    for module in (auth, admin, chat, tools, write, kb, index, erp, audit, meta, erp_sim):
        app.include_router(module.router)

    @app.get("/health", tags=["运维"])
    async def health():
        return {"status": "ok", "app_env": settings.app_env, "gateway": settings.erp_gateway}

    @app.on_event("startup")
    async def startup():
        logger.info("APP_STARTUP env=%s gateway=%s slot=%s",
                    settings.app_env, settings.erp_gateway, settings.active_index_slot)

    return app


app = create_app()
