"""M03 会话与对话路由（08 M03）：SSE 流式主入口 + 同步接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.contracts.dto import PageQuery, Principal
from app.core.container import build_chat_services, get_sys_session
from app.core.deps import current_principal
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/chat", tags=["M03-对话"])


@router.get("/sessions")
async def list_sessions(page: PageQuery = Depends(), principal: Principal = Depends(current_principal),
                        sys=Depends(get_sys_session)):
    chat, _ = build_chat_services(sys)
    result = await chat.list_sessions(principal, page)
    return ok(result.model_dump())


@router.post("/sessions")
async def create_session(payload: dict = {}, principal: Principal = Depends(current_principal),
                         sys=Depends(get_sys_session)):
    chat, _ = build_chat_services(sys)
    vo = await chat.create_session(principal, payload.get("title"))
    return ok(vo.model_dump())


@router.post("/messages/stream")
async def send_stream(payload: dict, principal: Principal = Depends(current_principal),
                      sys=Depends(get_sys_session)):
    chat, _ = build_chat_services(sys)
    sid = int(payload.get("session_id", 0) or 0)
    content = payload.get("content", "")
    request_trace = principal.trace_id

    async def gen():
        async for frame in chat.send(principal, sid, content):
            yield f"event: {frame.event}\ndata: {frame.model_dump_json()}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"X-Trace-Id": request_trace})


@router.post("/messages")
async def send_sync(payload: dict, principal: Principal = Depends(current_principal),
                    sys=Depends(get_sys_session)):
    from app.core.logging import get_trace_id
    chat, _ = build_chat_services(sys)
    result = await chat.send_sync(principal, int(payload.get("session_id", 0) or 0), payload.get("content", ""))
    data = result.model_dump()
    data["trace_id"] = get_trace_id() or "-"
    return ok(data)


@router.get("/sessions/{session_id}/messages")
async def history(session_id: int, principal: Principal = Depends(current_principal),
                  sys=Depends(get_sys_session)):
    chat, _ = build_chat_services(sys)
    msgs = await chat.history(principal, session_id)
    return ok([m.model_dump() for m in msgs])


@router.post("/messages/{message_id}/feedback")
async def feedback(message_id: str, payload: dict, principal: Principal = Depends(current_principal),
                   sys=Depends(get_sys_session)):
    from app.core.container import make_feedback_repo
    from app.core.async_bridge import run_sync
    repo = make_feedback_repo(sys)
    row = await run_sync(repo.save, message_id, principal.user_id,
                         is_correct=1 if payload.get("is_correct") else 0,
                         comment=payload.get("comment"))
    return ok({"message_id": message_id, "recorded": True})
