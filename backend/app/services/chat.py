"""会话与对话服务（T8 · 08 M03 / 09 §4.2，IChatService + IAgentOrchestrator）。

- create_session/list_sessions/history：会话与消息管理（Redis 5 轮上下文 + DB 元数据）；
- send：SSE 流式——run 编排 → 逐帧 yield（delta/done/error），审计 L5；
- 权限上下文不进 State/Prompt（R-07），scope 经内部传给 ToolService。
只依赖 contracts + core，编排图在 services/graphs 内部（R-31）。
"""
from __future__ import annotations

import json
import uuid
from typing import AsyncIterator

from app.contracts.dto import (
    AuditEvent, MessageVO, OrchestrationResult, Page, PageQuery, Principal, SSEFrame,
    SessionVO,
)
from app.contracts.protocols import IAuditService, IChatService
from app.core.async_bridge import run_sync


class Orchestrator:
    """IAgentOrchestrator 实现：包装 ChatGraph（依赖注入），注入运行时 Principal/Scope。

    graph 由 core/container 组装注入；本类不 static import graphs（dep_check 同级规则）。
    """

    def __init__(self, graph, scope_resolver) -> None:
        self._graph = graph
        self._scope = scope_resolver

    async def run(self, principal: Principal, session_id: str, content: str) -> OrchestrationResult:
        scope = await self._scope.resolve_async(principal.user_id) if self._scope else None
        state = {
            "trace_id": principal.trace_id or "-", "session_id": session_id,
            "user_content": content, "history": [], "params": {},
            "citations": [], "sources": [],
        }
        out = await self._graph.run(state, principal, scope)
        return OrchestrationResult(
            message_id=uuid.uuid4().hex, answer=out.get("answer", ""),
            sources=out.get("sources", []), usage={}, response_ms=out.get("response_ms"),
        )


class ChatService(IChatService):
    def __init__(self, cache_repo, audit_service: IAuditService, orchestrator, session_repo=None) -> None:
        self._cache = cache_repo
        self._audit = audit_service
        self._orch = orchestrator
        self._sessions = session_repo

    async def create_session(self, principal: Principal, title: str | None) -> SessionVO:
        from datetime import datetime
        sid = uuid.uuid4().hex[:12]
        vo = SessionVO(session_id=sid, title=title,
                       created_at=datetime.now().isoformat(timespec="seconds"),
                       status="active", message_count=0)
        if self._cache is not None:
            self._cache.save_session(principal.user_id, vo.model_dump())
        return vo

    async def list_sessions(self, principal: Principal, page: PageQuery) -> Page[SessionVO]:
        # 一期会话元数据在 Redis（A5 不落 MySQL 逐轮对话）。
        rows = self._cache.list_sessions(principal.user_id) if self._cache is not None else []
        vos = [SessionVO.model_validate(r) for r in rows]
        total = len(vos)
        start = (page.page - 1) * page.page_size
        return Page[SessionVO](items=vos[start:start + page.page_size], total=total,
                               page=page.page, page_size=page.page_size)

    async def get_session(self, principal: Principal, session_id: str) -> SessionVO | None:
        if self._cache is None:
            return None
        row = self._cache.get_session(principal.user_id, session_id)
        return SessionVO.model_validate(row) if row else None

    async def delete_session(self, principal: Principal, session_id: str) -> bool:
        if self._cache is None:
            return False
        row = self._cache.get_session(principal.user_id, session_id)
        if not row:
            return False
        self._cache.delete_session(principal.user_id, session_id)
        return True

    async def send(self, principal: Principal, session_id: str, content: str) -> AsyncIterator[SSEFrame]:
        """SSE 流式主入口：meta → delta（分块）→ done（含 sources），全程审计。"""
        result = await self._orch.run(principal, session_id, content)
        yield SSEFrame(event="meta", data={"message_id": result.message_id, "trace_id": principal.trace_id})
        text = result.answer
        step = 40
        for i in range(0, len(text), step):
            yield SSEFrame(event="delta", data={"content": text[i:i + step]})
            await __import__("asyncio").sleep(0)
        # 写入多轮上下文（X-21）：必须在 done 帧前完成，SSE 客户端读完 done 即断开。
        if self._cache is not None:
            from datetime import datetime
            now = datetime.now().isoformat(timespec="seconds")
            self._cache.append_context(session_id, principal.user_id, MessageVO(
                message_id=uuid.uuid4().hex, session_id=session_id, role="user",
                content=content, created_at=now,
            ))
            self._cache.append_context(session_id, principal.user_id, MessageVO(
                message_id=result.message_id, session_id=session_id, role="assistant",
                content=text, created_at=now,
                sources=[s.model_dump() for s in result.sources],
            ))
        yield SSEFrame(event="done", data={
            "message_id": result.message_id,
            "sources": [s.model_dump() for s in result.sources],
            "usage": result.usage, "response_ms": result.response_ms,
        })
        await self._audit.record(AuditEvent(
            user_id=principal.user_id, username=principal.username,
            event_type="chat", action="send", result="success",
            request_summary=content[:200], response_ms=result.response_ms,
            trace_id=principal.trace_id,
        ))

    async def send_sync(self, principal: Principal, session_id: str, content: str) -> OrchestrationResult:
        """M03-05 同步接口（测试/Mock 用）。"""
        result = await self._orch.run(principal, session_id, content)
        if self._cache is not None:
            from datetime import datetime
            now = datetime.now().isoformat(timespec="seconds")
            self._cache.append_context(session_id, principal.user_id, MessageVO(
                message_id=uuid.uuid4().hex, session_id=session_id, role="user",
                content=content, created_at=now,
            ))
            self._cache.append_context(session_id, principal.user_id, MessageVO(
                message_id=result.message_id, session_id=session_id, role="assistant",
                content=result.answer, created_at=now,
                sources=[s.model_dump() for s in result.sources],
            ))
        return result

    async def history(self, principal: Principal, session_id: str) -> list[MessageVO]:
        return self._cache.get_context(session_id, principal.user_id)


__all__ = ["ChatService", "Orchestrator"]
