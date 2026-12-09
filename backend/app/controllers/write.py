"""M06 业务写操作路由（08 M06）。所有端点用户二次确认后才调 Service（LLM 无执行权）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header

from app.contracts.dto import PageQuery, Principal, ToolCall
from app.contracts.errors import ValidationError, ErrorCode
from app.core.container import (
    build_write_service, build_audit_service, build_scope_resolver, get_sys_session,
)
from app.core.deps import current_principal
from app.core.logging import get_trace_id
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/tools/write", tags=["M06-写操作"])


def _svc(sys):
    return build_write_service(sys, audit=build_audit_service(sys), scope_resolver=build_scope_resolver(sys))


@router.post("/preview")
async def preview(payload: dict, principal: Principal = Depends(current_principal),
                  idem_key: str | None = Header(default=None, alias="Idempotency-Key"),
                  sys=Depends(get_sys_session)):
    call = ToolCall(tool_name=payload.get("tool_name", ""), params=payload.get("payload", {}),
                    principal=principal, trace_id=get_trace_id() or "-")
    vo = await _svc(sys).preview(call, idem_key or "", principal=principal)
    return ok(vo.model_dump())


@router.post("/confirm")
async def confirm(payload: dict, principal: Principal = Depends(current_principal),
                  sys=Depends(get_sys_session)):
    vo = await _svc(sys).confirm(principal, payload.get("req_no", ""))
    return ok(vo.model_dump())


@router.post("/approvals/{req_no}")
async def approve(req_no: str, payload: dict, principal: Principal = Depends(current_principal),
                  sys=Depends(get_sys_session)):
    vo = await _svc(sys).approve(principal, req_no, payload.get("result", "approved"))
    return ok(vo.model_dump())


@router.post("/execute")
async def execute(payload: dict, principal: Principal = Depends(current_principal),
                  idem_key: str | None = Header(default=None, alias="Idempotency-Key"),
                  sys=Depends(get_sys_session)):
    vo = await _svc(sys).execute(principal, payload.get("req_no", ""), idem_key=idem_key or "")
    return ok(vo.model_dump())


@router.post("/reversal")
async def reversal(payload: dict, principal: Principal = Depends(current_principal),
                   sys=Depends(get_sys_session)):
    vo = await _svc(sys).reverse(principal, payload.get("req_no", ""), payload.get("reason", ""))
    return ok(vo.model_dump())


@router.post("/requests/{req_no}/cancel")
async def cancel(req_no: str, principal: Principal = Depends(current_principal),
                 sys=Depends(get_sys_session)):
    vo = await _svc(sys).cancel(principal, req_no)
    return ok(vo.model_dump())


@router.get("/requests")
async def list_requests(status: str | None = None, page: PageQuery = Depends(),
                        principal: Principal = Depends(current_principal), sys=Depends(get_sys_session)):
    from app.core.async_bridge import run_sync
    svc = _svc(sys)
    filters = {"status": status} if status else {}
    items, total = await run_sync(svc.list_requests, filters, page)
    return ok({"items": [i.model_dump() for i in items], "total": total,
               "page": page.page, "page_size": page.page_size})


@router.get("/requests/{req_no}")
async def detail(req_no: str, principal: Principal = Depends(current_principal),
                 sys=Depends(get_sys_session)):
    from app.core.async_bridge import run_sync
    vo = await run_sync(_svc(sys).get_request, req_no)
    if not vo:
        raise ValidationError(ErrorCode.RESOURCE_NOT_FOUND, details={"req_no": req_no})
    return ok(vo.model_dump())
