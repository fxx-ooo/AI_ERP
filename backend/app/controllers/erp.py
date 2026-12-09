"""M09 ERP 单据与主数据路由（08 M09）。经 ErpGateway 抽象，db/http 切换不改本层。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.contracts.dto import Principal
from app.core.async_bridge import run_sync
from app.core.container import get_sys_session, build_scope_resolver, erp_gateway
from app.core.deps import current_principal, require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/erp", tags=["M09-ERP单据"])


@router.get("/bills/{bill_type}/{bill_no}")
async def get_bill(bill_type: str, bill_no: str, principal: Principal = Depends(current_principal),
                   sys=Depends(get_sys_session)):
    scope = await build_scope_resolver(sys).resolve_async(principal.user_id)
    vo = await erp_gateway().get_bill(bill_type, bill_no, scope)
    return ok(vo.model_dump())


@router.get("/dict/{dict_type}")
async def get_dict(dict_type: str, principal: Principal = Depends(current_principal),
                   sys=Depends(get_sys_session)):
    scope = await build_scope_resolver(sys).resolve_async(principal.user_id)
    rows = await erp_gateway().dict(dict_type, scope)
    return ok(rows)
