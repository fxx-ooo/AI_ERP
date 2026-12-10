"""HttpErpGateway（ERP_GATEWAY=http）· 09 §5.5 / 08 M13 / C 方案。

调用同进程 /api/v1/erp-sim/* 内部路由，携带 X-Internal-Token + X-Scope-* + X-Trace-Id；
erp-sim 路由复用同一 query_engine/write_engine（同一数据源、同一 SQL、同一 L3 脱敏），
因此与 db 实现天然同参同结果（M13-08 契约一致性）。

- scope_* 只在内部可信 HTTP 头出现，绝不进入对外接口/前端/LLM（M13 红线）；
- 用 httpx.AsyncClient（ASGI transport 可注入，避免真起端口）；
- 写操作 TxContext 经 erp-sim 内事务 + 幂等补偿（X-09），上层契约一致。
"""
from __future__ import annotations

from typing import Any

import httpx

from app.contracts.dto import (
    BillVO, HealthVO, QueryResult, ReverseResult, WriteExecResult, DataScope,
)
from app.contracts.errors import DataSourceError, ErrorCode, NotFoundError
from app.core.config import get_settings
from app.dao.l2_scope import scope_header_values


class HttpErpGateway:
    """IErpGateway 的 http 实现；base_url 默认指向本进程 erp-sim 路由。"""

    def __init__(self, base_url: str = "http://erp-sim.local", transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._base = base_url
        s = get_settings()
        self._headers = {
            "X-Internal-Token": s.internal_erp_token,
        }
        self._client = httpx.AsyncClient(base_url=base_url, transport=transport, timeout=30.0)

    def _scope_headers(self, scope: DataScope | None) -> dict[str, str]:
        vals = scope_header_values(scope)
        return {k: v for k, v in vals.items() if v is not None}

    async def _post(self, path: str, payload: dict, *, scope=None, trace_id=None, idem_key=None) -> dict:
        headers = dict(self._headers)
        headers.update(self._scope_headers(scope))
        if trace_id:
            headers["X-Trace-Id"] = trace_id
        if idem_key:
            headers["X-Idempotency-Key"] = idem_key
        try:
            resp = await self._client.post(path, json=payload, headers=headers)
        except Exception as exc:
            raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"http": path, "err": str(exc)}) from exc
        body = resp.json()
        if resp.status_code == 404:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details=body.get("data"))
        if resp.status_code >= 500:
            raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"http": resp.status_code})
        if body.get("code") not in (0, None):
            raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"code": body.get("code")})
        return body.get("data") or {}

    async def query(self, tool_name, params, scope, trace_id) -> QueryResult:
        data = await self._post(f"/api/v1/erp-sim/query/{tool_name}", params, scope=scope, trace_id=trace_id)
        return QueryResult.model_validate(data)

    async def write(self, tool_name, payload, scope, idem_key, tx) -> WriteExecResult:
        data = await self._post(
            f"/api/v1/erp-sim/write/{tool_name}", payload,
            scope=scope, trace_id=getattr(tx, "trace_id", None), idem_key=idem_key,
        )
        return WriteExecResult.model_validate(data)

    async def reverse(self, bill_no, reversal_type, tx, *, tool_name: str | None = None) -> ReverseResult:
        data = await self._post(
            f"/api/v1/erp-sim/reversal/{bill_no}",
            {"reversal_type": reversal_type, "tool_name": tool_name},
            trace_id=getattr(tx, "trace_id", None),
        )
        return ReverseResult.model_validate(data)

    async def get_bill(self, bill_type, bill_no, scope) -> BillVO:
        try:
            resp = await self._client.get(
                f"/api/v1/erp-sim/bills/{bill_type}/{bill_no}",
                headers={**self._headers, **self._scope_headers(scope)},
            )
        except Exception as exc:
            raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"http": "get_bill", "err": str(exc)}) from exc
        if resp.status_code == 404:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"bill_no": bill_no})
        return BillVO.model_validate(resp.json().get("data") or {})

    async def dict(self, dict_type, scope) -> list[dict]:
        resp = await self._client.get(
            f"/api/v1/erp-sim/dict/{dict_type}",
            headers={**self._headers, **self._scope_headers(scope)},
        )
        return resp.json().get("data") or []

    async def health(self) -> HealthVO:
        try:
            resp = await self._client.get("/api/v1/erp-sim/health", headers=self._headers)
            return HealthVO.model_validate(resp.json().get("data") or {})
        except Exception as exc:
            return HealthVO(status="degraded", gateway_mode="http", internal_only=True)

    async def aclose(self) -> None:
        await self._client.aclose()


__all__ = ["HttpErpGateway"]
