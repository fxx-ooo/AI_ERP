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
        reversal = r3.json()["data"]
        assert reversal["reverse_bill_no"].startswith("RV")  # 网关生成，非 Service 伪造
        assert reversal["reversal_status"] in ("reversed", "success")

        # ERP 原单确实被标记冲销（不是只在系统库改状态）
        s = get_erp_session_factory()()
        try:
            row = s.execute(text("SELECT bill_status, remark FROM erp_po_main WHERE order_no=:b"),
                            {"b": bill_no}).first()
            assert row is not None
            assert row[0] == "已冲销", f"ERP 状态未回写: {row}"
            assert "已冲销" in (row[1] or "")
        finally:
            s.close()

        # 撤销单落库，冲销单号与出参一致
        from app.dao.database import get_sys_session_factory
        sys_s = get_sys_session_factory()()
        try:
            rec = sys_s.execute(text(
                "SELECT reverse_bill_no, reversal_status FROM sys_write_reversal WHERE req_no=:r"
            ), {"r": req_no}).first()
            assert rec is not None
            assert rec[0] == reversal["reverse_bill_no"]
        finally:
            sys_s.close()

        detail = client.get(f"/api/v1/tools/write/requests/{req_no}", headers=admin_headers)
        assert detail.json()["data"]["status"] == "reversed"
    finally:
        _cleanup(bill_no)


def test_reverse_failure_keeps_executed(client, admin_headers):
    """ERP 冲销失败时系统库必须保持 executed，撤销单记 failed（不出现假 reversed）。"""
    from app.dao.database import get_sys_session_factory
    payload = {
        "tool_name": "do_purchase_order",
        "payload": {"dept_code": "D07", "supplier_code": "S001", "buyer_code": "E001",
                    "items": [{"material_code": "M001", "qty": 1}]},
    }
    req_no = client.post("/api/v1/tools/write/preview", json=payload,
                         headers=admin_headers).json()["data"]["req_no"]
    client.post("/api/v1/tools/write/confirm", json={"req_no": req_no}, headers=admin_headers)
    client.post(f"/api/v1/tools/write/approvals/{req_no}",
                json={"result": "approved"}, headers=admin_headers)
    # 不发 execute，直接伪造一个已执行单（erp_bill_no 指向不存在的单据）
    s = get_sys_session_factory()()
    try:
        s.execute(text("UPDATE sys_write_request SET status='executed', "
                       "erp_bill_no='PO_NOT_EXIST_0001' WHERE req_no=:r"), {"r": req_no})
        s.commit()
    finally:
        s.close()

    r = client.post("/api/v1/tools/write/reversal",
                    json={"req_no": req_no, "reason": "失败路径测试"}, headers=admin_headers)
    assert r.status_code in (400, 409, 503), r.text[:400]

    s = get_sys_session_factory()()
    try:
        status = s.execute(text("SELECT status FROM sys_write_request WHERE req_no=:r"),
                           {"r": req_no}).scalar()
        rec = s.execute(text(
            "SELECT reversal_status, fail_reason FROM sys_write_reversal "
            "WHERE req_no=:r ORDER BY id DESC LIMIT 1"
        ), {"r": req_no}).first()
    finally:
        s.close()
    assert status == "executed", f"失败撤销不得改状态: {status}"
    assert rec and rec[0] == "failed" and rec[1]


def test_confirm_after_10min_expiry_is_blocked(client, admin_headers):
    """T-32：预览超过 write_confirm_ttl 后确认必须被拒并落 expired。

    不真实等待 10 分钟：直接把 confirm_expire_at 改到过去（时间推进等价），
    验证 confirm 的状态机门禁 + expired 落库 + ERP 零写入。
    """
    from datetime import datetime
    from app.dao.database import get_sys_session_factory

    before = _count_erp()
    payload = {
        "tool_name": "do_purchase_order",
        "payload": {"dept_code": "D07", "supplier_code": "S001", "buyer_code": "E001",
                    "items": [{"material_code": "M001", "qty": 1}]},
    }
    req_no = client.post("/api/v1/tools/write/preview", json=payload,
                         headers=admin_headers).json()["data"]["req_no"]

    # 时间推进：把确认截止时间挪到 10 分钟之前
    s = get_sys_session_factory()()
    try:
        # 用绝对早的时间戳，避免本地时间/UTC 歧义（_now() 走 UTC）
        s.execute(text("UPDATE sys_write_request SET confirm_expire_at=:t WHERE req_no=:r"),
                  {"t": datetime(2000, 1, 1), "r": req_no})
        s.commit()
    finally:
        s.close()

    r = client.post("/api/v1/tools/write/confirm", json={"req_no": req_no},
                    headers=admin_headers)
    assert r.status_code == 409, r.text[:400]
    assert r.json()["code"] == 5001  # WRITE_STATE_CONFLICT / expired

    s = get_sys_session_factory()()
    try:
        status = s.execute(text("SELECT status FROM sys_write_request WHERE req_no=:r"),
                           {"r": req_no}).scalar()
    finally:
        s.close()
    assert status == "expired", f"过期单必须落 expired: {status}"
    assert _count_erp() == before  # 过期链路绝不写 ERP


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
