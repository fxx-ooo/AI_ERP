"""T12 一期 9 步主演示脚本（本地联调，可复现、无阻塞）。

用法：python scripts/demo_walkthrough.py

每步调用真实 FastAPI TestClient（不走 mock），打印 [PASS]/[FAIL] 与关键证据；
任一步失败 → 退出码 1。步骤对应 `docs/01-需求评审纪要.md §10` 与
`M12-04 GET /api/v1/meta/demo-script` 的 9 步清单。

说明：种子口令不落代码/日志，第 1 步验证验证码链路 + 错误口令拒绝，
后续步骤用测试会话签发合法 JWT（与 pytest conftest 同一机制），
从而在不暴露口令的前提下走真实鉴权与业务链路。
"""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import make_token, new_jti
from app.dao.database import get_sys_session_factory
from app.dao.repositories.mysql import SessionRepository
from app.main import create_app

BASE = "/api/v1"
PASS, FAIL = "[PASS]", "[FAIL]"
_failures: list[str] = []


def check(step: int, title: str, ok: bool, evidence: str = "") -> None:
    mark = PASS if ok else FAIL
    print(f"{mark} 步骤{step} {title}" + (f" — {evidence}" if evidence else ""))
    if not ok:
        _failures.append(f"步骤{step} {title}: {evidence}")


def issue_token(username: str, role_code: str, role_id: int) -> str:
    s = get_sys_session_factory()()
    try:
        uid = s.execute(text("SELECT id FROM sys_user WHERE username=:n"), {"n": username}).scalar()
        ver = s.execute(text("SELECT token_version FROM sys_user WHERE id=:u"), {"u": uid}).scalar()
        perms = [r[0] for r in s.execute(text(
            "SELECT p.perm_code FROM sys_role_permission rp JOIN sys_permission p "
            "ON p.id=rp.permission_id WHERE rp.role_id=:r"
        ), {"r": role_id})]
        jti = new_jti()
        SessionRepository(s).create(
            uid, jti, ver, datetime.now() + timedelta(hours=8), ip="127.0.0.1", ua="demo"
        )
        s.commit()
        return make_token(user_id=uid, username=username, jti=jti, token_version=ver,
                          role_codes=[role_code], perm_codes=perms, session_id=uuid.uuid4().hex)
    finally:
        s.close()


def body(resp):
    try:
        return resp.json()
    except Exception:
        return {}


def main() -> int:
    client = TestClient(create_app())
    admin = {"Authorization": "Bearer " + issue_token("chenlx", "R01", 1)}
    sales = {"Authorization": "Bearer " + issue_token("wanghy", "R02", 2)}

    # 1. 登录（验证码）
    cap = body(client.post(f"{BASE}/auth/captcha"))
    cap_ok = cap.get("code") == 0 and bool(cap.get("data", {}).get("captcha_id"))
    bad = client.post(f"{BASE}/auth/login", json={
        "username": "chenlx", "password": "definitely-wrong", "captcha": "0000",
        "captcha_id": cap.get("data", {}).get("captcha_id", ""),
    })
    check(1, "登录验证码链路 + 错误口令拒绝", cap_ok and bad.status_code != 200,
          f"captcha={'ok' if cap_ok else 'fail'}, bad_login_http={bad.status_code}")

    # 2. 三维数据权限配置入口（POST 保存；此处只读验证管理接口已授权）
    users = body(client.get(f"{BASE}/admin/users", params={"page": 1, "page_size": 3}, headers=admin))
    s2 = get_sys_session_factory()()
    try:
        n_scope = s2.execute(text("SELECT COUNT(*) FROM sys_user_data_scope WHERE business_type='all'")).scalar()
    finally:
        s2.close()
    check(2, "三维数据权限入口可用", users.get("code") == 0 and n_scope > 0,
          f"users_code={users.get('code')}, all_scopes={n_scope}")

    # 3. 新建会话
    sess = client.post(f"{BASE}/chat/sessions", json={"title": "T12 联调"}, headers=admin)
    sid = (body(sess).get("data") or {}).get("session_id")
    check(3, "新建会话", sess.status_code == 200 and sid is not None, f"session_id={sid}")

    # 4. 业务查询（L2 过滤生效）
    q = body(client.post(f"{BASE}/tools/query/query_inventory",
                         json={"params": {"page": 1, "page_size": 5}}, headers=admin))
    d = q.get("data") or {}
    check(4, "业务查询 + L2 过滤", q.get("code") == 0 and d.get("total", 0) > 0 and d.get("scope_applied"),
          f"total={d.get('total')}, scope_applied={d.get('scope_applied')}")

    # 5. 越权夹带被拦截
    sm = body(client.post(f"{BASE}/tools/query/query_finished_inbound", json={"params": {
        "page": 1, "scope_wh_code": "W01", "all_warehouse": "true"}}, headers=sales))
    own = body(client.post(f"{BASE}/tools/query/query_finished_inbound",
                           json={"params": {"page": 1}}, headers=sales))
    same = (sm.get("data") or {}).get("total") == (own.get("data") or {}).get("total")
    check(5, "越权夹带被丢弃", sm.get("code") == 0 and same,
          f"smuggled={(sm.get('data') or {}).get('total')}, normal={(own.get('data') or {}).get('total')}")

    # 6. 文档问答（RAG 溯源）
    rag = body(client.post(f"{BASE}/kb/search/test",
                           json={"domain": "purchase", "question": "采购订单审批流程"}, headers=admin))
    cites = rag.get("data") or []
    check(6, "RAG 检索（溯源接口）", rag.get("code") == 0,
          f"citations={len(cites) if isinstance(cites, list) else cites}")

    # 7. 写操作预览→确认→审批→执行
    idem = "demo-" + uuid.uuid4().hex
    payload = {"tool_name": "do_purchase_order", "payload": {
        "dept_code": "D07", "supplier_code": "S001", "buyer_code": "E001",
        "items": [{"material_code": "M001", "qty": 2, "unit_price": 12.5}]}}
    hdr = {**admin, "Idempotency-Key": idem}
    pv = body(client.post(f"{BASE}/tools/write/preview", json=payload, headers=hdr))
    req_no = (pv.get("data") or {}).get("req_no")
    client.post(f"{BASE}/tools/write/confirm", json={"req_no": req_no}, headers=admin)
    client.post(f"{BASE}/tools/write/approvals/{req_no}", json={"result": "approved"}, headers=admin)
    ex = body(client.post(f"{BASE}/tools/write/execute", json={"req_no": req_no}, headers=hdr))
    bill = (ex.get("data") or {}).get("erp_bill_no")
    check(7, "写操作全链路", bool(req_no) and (ex.get("data") or {}).get("status") == "executed",
          f"req_no={req_no}, bill_no={bill}")

    # 8. 自助撤销（ERP 实际回写）
    if bill:
        rv = body(client.post(f"{BASE}/tools/write/reversal",
                              json={"req_no": req_no, "reason": "T12 演示撤销"}, headers=admin))
        from app.dao.database import get_erp_session_factory
        e = get_erp_session_factory()()
        try:
            st = e.execute(text("SELECT bill_status FROM erp_po_main WHERE order_no=:b"),
                           {"b": bill}).scalar()
        finally:
            e.close()
        check(8, "自助撤销 + ERP 冲销回写",
              rv.get("code") == 0 and st == "已冲销",
              f"reverse_no={(rv.get('data') or {}).get('reverse_bill_no')}, erp_status={st}")
        # 清理演示数据
        s = get_sys_session_factory()()
        e = get_erp_session_factory()()
        try:
            e.execute(text("DELETE FROM erp_po_detail WHERE order_no=:b"), {"b": bill})
            e.execute(text("DELETE FROM erp_po_main WHERE order_no=:b"), {"b": bill})
            e.commit()
            s.execute(text("DELETE FROM sys_write_reversal WHERE req_no=:r"), {"r": req_no})
            s.execute(text("DELETE FROM sys_write_request WHERE req_no=:r"), {"r": req_no})
            s.commit()
        finally:
            s.close(); e.close()
    else:
        check(8, "自助撤销 + ERP 冲销回写", False, "步骤7未产出单据号，跳过撤销")

    # 9. 审计查询
    logs = body(client.get(f"{BASE}/audit/logs", params={"page": 1, "page_size": 5}, headers=admin))
    check(9, "审计日志可查", logs.get("code") == 0,
          f"total={(logs.get('data') or {}).get('total')}")

    print("\n" + ("=" * 56))
    if _failures:
        print(f"演示失败 {len(_failures)} 步：")
        for f in _failures:
            print("  -", f)
        return 1
    print("9 步演示全部通过（T12 主验收脚本）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
