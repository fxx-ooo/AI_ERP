"""M04 工具元数据 + M05 只读工具执行路由（08 M04/M05）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request

from app.contracts.dto import DataScope, Principal, ToolCall
from app.contracts.errors import ValidationError, ErrorCode
from app.core.async_bridge import run_sync
from app.core.container import (
    build_scope_resolver, build_tool_service, build_audit_service,
    tool_columns, get_sys_session,
)
from app.core.deps import current_principal
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/tools", tags=["M04/M05-工具"])


@router.get("")
async def list_tools(domain: str | None = None, principal: Principal = Depends(current_principal),
                     sys=Depends(get_sys_session)):
    svc = build_tool_service(sys, audit=build_audit_service(sys), scope_resolver=build_scope_resolver(sys))
    tools = await svc.list_tools(principal, domain)
    return ok([t.model_dump() for t in tools])


@router.get("/{tool_name}")
async def tool_detail(tool_name: str, principal: Principal = Depends(current_principal),
                      sys=Depends(get_sys_session)):
    from app.contracts.tool_catalog import TOOL_BY_NAME, describe
    spec = TOOL_BY_NAME.get(tool_name)
    if not spec:
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"tool_name": tool_name})
    return ok(describe(spec))


@router.get("/{tool_name}/schema")
async def tool_schema(tool_name: str, principal: Principal = Depends(current_principal),
                      sys=Depends(get_sys_session)):
    svc = build_tool_service(sys, audit=build_audit_service(sys), scope_resolver=build_scope_resolver(sys))
    schema = await svc.get_schema(principal, tool_name)
    return ok(schema.model_dump())


@router.post("/{tool_name}/schema/validate")
async def validate_schema(tool_name: str, payload: dict, principal: Principal = Depends(current_principal),
                          sys=Depends(get_sys_session)):
    svc = build_tool_service(sys, audit=build_audit_service(sys), scope_resolver=build_scope_resolver(sys))
    clean = await svc.validate_params(tool_name, payload.get("params", payload))
    return ok({"valid": True, "clean_params": clean})


@router.post("/query/{tool_name}")
async def execute_query(tool_name: str, payload: dict, request: Request,
                        principal: Principal = Depends(current_principal), sys=Depends(get_sys_session)):
    from app.core.logging import get_trace_id
    svc = build_tool_service(sys, audit=build_audit_service(sys), scope_resolver=build_scope_resolver(sys))
    scope = await build_scope_resolver(sys).resolve_async(principal.user_id)
    call = ToolCall(tool_name=tool_name, params=payload.get("params", payload),
                    principal=principal, trace_id=get_trace_id() or "-")
    result = await svc.execute_query(call, scope, trace_id=get_trace_id())
    return ok(result.model_dump())


@router.get("/query/{tool_name}/columns")
async def tool_columns(tool_name: str, principal: Principal = Depends(current_principal),
                       sys=Depends(get_sys_session)):
    return ok([{"name": c, "type": "string"} for c in tool_columns(tool_name)])
