"""M06 写操作全链路集成测试：预览不落 ERP → 确认 → 自批 → 执行 → 幂等 → 撤销。"""
from __future__ import annotations

import uuid

from sqlalchemy import text

from app.dao.database import get_erp_session_factory


def _count_erp():
    s = get_erp_session_factory()()
    try:
        return s.execute(text("SELECT COUNT(*) FROM erp_po_main WHERE is_deleted=0")).scalar()
    finally:
        s.close()


def _cleanup(bill_no: str | None):
    if not bill_no:
        return
    s = get_erp_session_factory()()
    try:
        s.execute(text("DELETE FROM erp_po_detail WHERE order_no=:b"), {"b": bill_no})
        s.execute(text("DELETE FROM erp_po_main WHERE order_no=:b"), {"b": bill_no})
        s.commit()
    finally:
        s.close()


def test_write_happy_path_and_idempotency(client, admin_headers):
    before = _count_erp()
    idem = "pytest-" + uuid.uuid4().hex
    payload = {
        "tool_name": "do_purchase_order",
        "payload": {
            "dept_code": "D07",
            "supplier_code": "S001",
            "buyer_code": "E001",
            "items": [{"material_code": "M001", "qty": 10, "unit_price": 12.5}],
        },
    }
    hdr = {**admin_headers, "Idempotency-Key": idem}
    bill_no = None
    try:
        # 1) 预览：只写系统库，ERP 行数不变
        r = client.post("/api/v1/tools/write/preview", json=payload, headers=hdr)
        assert r.status_code == 200, r.text[:500]
        req_no = r.json()["data"]["req_no"]
        assert r.json()["data"]["status"] == "preview"
        assert _count_erp() == before

        # 2) 确认 → 3) 一期自批
        assert client.post("/api/v1/tools/write/confirm",
                           json={"req_no": req_no}, headers=admin_headers).json()["data"]["status"] == "confirmed"
        assert client.post(f"/api/v1/tools/write/approvals/{req_no}",
                           json={"result": "approved"}, headers=admin_headers).json()["data"]["status"] == "approved"

        # 4) 执行：真实落 ERP
        r = client.post("/api/v1/tools/write/execute", json={"req_no": req_no}, headers=hdr)
        assert r.status_code == 200, r.text[:500]
        executed = r.json()["data"]
        assert executed["status"] == "executed"
        bill_no = executed["erp_bill_no"]
        assert bill_no and _count_erp() == before + 1

        # 5) 幂等：同 key 重复执行不产生第二张单
        r2 = client.post("/api/v1/tools/write/execute", json={"req_no": req_no}, headers=hdr)
        assert r2.status_code == 200
        assert r2.json()["data"]["erp_bill_no"] == bill_no
        assert _count_erp() == before + 1

        # 6) 撤销：状态机到 reversed
        r3 = client.post("/api/v1/tools/write/reversal",
                         json={"req_no": req_no, "reason": "pytest 撤销"}, headers=admin_headers)
        assert r3.status_code == 200, r3.text[:500]
        detail = client.get(f"/api/v1/tools/write/requests/{req_no}", headers=admin_headers)
        assert detail.json()["data"]["status"] == "reversed"
    finally:
        _cleanup(bill_no)


def test_cancel_lands_expired(client, admin_headers):
    payload = {
        "tool_name": "do_purchase_order",
        "payload": {"dept_code": "D07", "supplier_code": "S001", "buyer_code": "E001",
                    "items": [{"material_code": "M001", "qty": 1}]},
    }
    req_no = client.post("/api/v1/tools/write/preview", json=payload,
                         headers=admin_headers).json()["data"]["req_no"]
    r = client.post(f"/api/v1/tools/write/requests/{req_no}/cancel",
                    headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "expired"  # U-11
