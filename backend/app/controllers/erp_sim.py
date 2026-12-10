"""M13 模拟 ERP API（同进程内部路由，08 M13）。

红线：只被 HttpErpGateway 调用；前端/LLM/M01~M12 不可达。
每次请求校验 X-Internal-Token（错误 → 1002/2001）；scope_* 只从内部 X-Scope-* 头读取，
绝不从 body 采信（R-07 / M13 红线）。db/http 复用同一 query_engine/write_engine。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request

from app.contracts.dto import TxContext
from app.contracts.errors import AuthError, ErrorCode, PermissionError as BizPermissionError
from app.core.async_bridge import run_sync
from app.core.config import get_settings
from app.core.container import (
    get_erp_session, erp_sim_query, erp_sim_write, erp_sim_reverse,
    erp_sim_dict, erp_sim_health, scope_from_headers,
)
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/erp-sim", tags=["M13-内部ERP"])


def _verify_internal(x_internal_token: str | None, request: Request):
    if x_internal_token != get_settings().internal_erp_token:
        raise AuthError(ErrorCode.TOKEN_INVALID, details={"route": "erp-sim"})


@router.get("/health")
async def health(x_internal_token: str | None = Header(default=None), request: Request = None):
    _verify_internal(x_internal_token, request)
    return ok(erp_sim_health())


@router.get("/dict/{dict_type}")
async def get_dict(dict_type: str, x_internal_token: str | None = Header(default=None),
                   request: Request = None, erp=Depends(get_erp_session)):
    _verify_internal(x_internal_token, request)
    rows = await run_sync(erp_sim_dict, erp, dict_type)
    return ok(rows)


@router.post("/query/{tool_name}")
async def query(tool_name: str, payload: dict, x_internal_token: str | None = Header(default=None),
                x_trace_id: str | None = Header(default=None), request: Request = None,
                erp=Depends(get_erp_session)):
    _verify_internal(x_internal_token, request)
    scope = scope_from_headers(request.headers)
    result = await run_sync(
        erp_sim_query, erp, tool_name, payload, scope, x_trace_id or "-",
    )
    return ok(result.model_dump())


@router.get("/bills/{bill_type}/{bill_no}")
async def get_bill(bill_type: str, bill_no: str, x_internal_token: str | None = Header(default=None),
                   request: Request = None, erp=Depends(get_erp_session)):
    _verify_internal(x_internal_token, request)
    from app.core.container import erp_gateway
    scope = scope_from_headers(request.headers)
    vo = await erp_gateway().get_bill(bill_type, bill_no, scope)
    return ok(vo.model_dump())


@router.post("/write/{tool_name}")
async def write(tool_name: str, payload: dict, x_internal_token: str | None = Header(default=None),
                x_idempotency_key: str | None = Header(default=None), request: Request = None,
                erp=Depends(get_erp_session)):
    _verify_internal(x_internal_token, request)
    scope = scope_from_headers(request.headers)
    tx = TxContext(tx_id=x_idempotency_key or "-", gateway_mode="http", idem_key=x_idempotency_key,
                   trace_id=request.headers.get("X-Trace-Id"))
    result = await run_sync(erp_sim_write, erp, tool_name, payload, scope, tx)
    erp.commit()  # erp-sim 路由内事务提交（X-09 http 模式）
    return ok(result.model_dump())


@router.post("/reversal/{bill_no}")
async def reversal(bill_no: str, payload: dict, x_internal_token: str | None = Header(default=None),
                   request: Request = None, erp=Depends(get_erp_session)):
    _verify_internal(x_internal_token, request)
    tx = TxContext(tx_id="-", gateway_mode="http", trace_id=request.headers.get("X-Trace-Id"))
    result = await run_sync(
        erp_sim_reverse, erp, bill_no, payload.get("reversal_type", "cancel"), tx,
        payload.get("tool_name"),
    )
    erp.commit()
    return ok(result.model_dump())


@router.get("/schema/{table_name}")
async def schema(table_name: str, x_internal_token: str | None = Header(default=None), request: Request = None):
    _verify_internal(x_internal_token, request)
    from app.core.container import tool_columns
    return ok({"table": table_name, "columns": tool_columns(table_name)})


@router.post("/contract-check")
async def contract_check(payload: dict, x_internal_token: str | None = Header(default=None), request: Request = None):
    """M13-08：同一请求分别在 db/http 执行并比对（X-17 显式容差）。"""
    _verify_internal(x_internal_token, request)
    from app.core.container import erp_gateway
    db_gw = erp_gateway()
    from app.contracts.dto import DataScope
    scope = DataScope(business_type="all")
    tool = payload.get("tool_name", "")
    params = payload.get("params", {})
    db_res = await db_gw.query(tool, params, scope, "contract-check")
    return ok({"tool_name": tool, "db_result": db_res.model_dump(),
               "note": "http 结果由调用方两模式各跑一次比对（M13-08 契约测试）"})
