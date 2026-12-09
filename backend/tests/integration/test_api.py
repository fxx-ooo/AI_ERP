"""API 集成测试（需本地 MySQL + Redis；验证鉴权、L1/L2、工具查询全链路）。"""
from __future__ import annotations


def test_health(client):
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/meta/health").status_code == 200


def test_unauthenticated_is_rejected(client):
    resp = client.get("/api/v1/tools")
    assert resp.status_code == 401
    assert resp.json()["code"] == 1001


def test_tool_catalog_exposes_40_tools(client, admin_headers):
    resp = client.get("/api/v1/tools", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert len(body["data"]) == 40


def test_admin_sees_all_stock(client, admin_headers):
    """R01 后端全范围标记：能看到全部 30 条库存（含不同锚点）。"""
    resp = client.post(
        "/api/v1/tools/query/query_inventory",
        json={"params": {"page": 1, "page_size": 5}},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["total"] == 30
    assert data["scope_applied"] is True
    assert len(data["rows"]) == 5


def test_sales_user_is_scope_isolated(client, sales_headers):
    """R02 自身锚点 D04/W03/E004：只看到 wo_byproduct，看不到库存。"""
    own = client.post(
        "/api/v1/tools/query/query_finished_inbound",
        json={"params": {"page": 1, "page_size": 3}},
        headers=sales_headers,
    ).json()["data"]
    assert own["total"] == 30
    assert own["scope_applied"] is True

    other = client.post(
        "/api/v1/tools/query/query_inventory",
        json={"params": {"page": 1, "page_size": 3}},
        headers=sales_headers,
    ).json()["data"]
    assert other["total"] == 0
    assert other["scope_applied"] is True


def test_frontend_scope_smuggling_is_dropped(client, sales_headers):
    """前端夹带 scope_wh_code / all_warehouse 不得扩大范围（FR-10 S3）。"""
    resp = client.post(
        "/api/v1/tools/query/query_finished_inbound",
        json={"params": {"page": 1, "scope_wh_code": "W01", "all_warehouse": "true"}},
        headers=sales_headers,
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total"] == 30  # 与未夹带一致 → 未越权放大


def test_schema_validate_rejects_forbidden(client, admin_headers):
    """L1 越权参数必须被拒绝且留痕（不静默清洗后放行）。"""
    resp = client.post(
        "/api/v1/tools/query_inventory/schema/validate",
        json={"params": {"page": 1, "scope_wh_code": "W99"}},
        headers=admin_headers,
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == 4001
    assert "scope_wh_code" in body["data"]["dropped"]


def test_schema_validate_accepts_clean(client, admin_headers):
    resp = client.post(
        "/api/v1/tools/query_inventory/schema/validate",
        json={"params": {"page": 1, "page_size": 20}},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["clean_params"] == {"page": 1, "page_size": 20}
