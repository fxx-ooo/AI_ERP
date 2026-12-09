"""M13-08 契约测试：db / http 两种 ERP 网关同参同结果。"""
from __future__ import annotations

import asyncio

import httpx
import pytest

from app.core.scope_resolver import full_access_scope
from app.dao.erp_gateway.db_impl import DbErpGateway
from app.dao.erp_gateway.http_impl import HttpErpGateway


def test_db_gateway_query():
    result = asyncio.run(DbErpGateway().query(
        "query_inventory", {"page": 1, "page_size": 5}, full_access_scope(), "trace-db"
    ))
    assert result.total == 30
    assert len(result.rows) == 5
    assert result.columns


def test_db_and_http_gateway_same_result(app):
    """同一 tool_name + params + scope，两实现必须返回一致数据（data_time 除外）。"""
    scope = full_access_scope()
    params = {"page": 1, "page_size": 5}

    db_result = asyncio.run(DbErpGateway().query("query_inventory", params, scope, "trace-db"))

    transport = httpx.ASGITransport(app=app)
    http_gw = HttpErpGateway(transport=transport)
    try:
        http_result = asyncio.run(http_gw.query("query_inventory", params, scope, "trace-http"))
    finally:
        asyncio.run(http_gw.aclose())

    assert http_result.total == db_result.total
    assert http_result.columns == db_result.columns
    assert http_result.rows == db_result.rows
    assert http_result.scope_applied == db_result.scope_applied


def test_http_gateway_scope_not_in_response(app):
    """scope_* 不得出现在对外响应体（内部头只走 erp-sim）。"""
    transport = httpx.ASGITransport(app=app)
    gw = HttpErpGateway(transport=transport)
    try:
        result = asyncio.run(gw.query(
            "query_inventory", {"page": 1, "page_size": 1}, full_access_scope(), "t"
        ))
    finally:
        asyncio.run(gw.aclose())
    assert result.trace_id == "t"
    payload = result.model_dump()
    # 只允许结果标记 scope_applied，不得回传任何三维权限值
    assert not {"scope_dept_code", "scope_wh_code", "scope_emp_code"} & payload.keys()
    assert payload["scope_applied"] is True
