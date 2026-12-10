"""pytest 共享夹具：本地 MySQL/Redis 可用时跑集成测试；纯单测不依赖外部服务。"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import make_token, new_jti
from app.dao.database import get_sys_session_factory
from app.dao.repositories.mysql import SessionRepository


def issue_token(username: str, role_code: str, role_id: int) -> str:
    """签发一个合法的测试会话 + JWT（不经过登录接口，避免依赖种子口令）。"""
    session = get_sys_session_factory()()
    try:
        uid = session.execute(
            text("SELECT id FROM sys_user WHERE username=:n"), {"n": username}
        ).scalar()
        ver = session.execute(
            text("SELECT token_version FROM sys_user WHERE id=:u"), {"u": uid}
        ).scalar()
        perms = [r[0] for r in session.execute(text(
            "SELECT p.perm_code FROM sys_role_permission rp "
            "JOIN sys_permission p ON p.id=rp.permission_id WHERE rp.role_id=:r"
        ), {"r": role_id})]
        jti, sid = new_jti(), uuid.uuid4().hex
        repo = SessionRepository(session)
        repo.create(uid, jti, ver, datetime.now() + timedelta(hours=8),
                    ip="127.0.0.1", ua="pytest")
        repo.commit()
        return make_token(
            user_id=uid, username=username, jti=jti, token_version=ver,
            role_codes=[role_code], perm_codes=perms, session_id=sid,
        )
    finally:
        session.close()


@pytest.fixture(scope="session")
def app():
    from app.main import create_app
    return create_app()


@pytest.fixture(autouse=True)
def _isolate_rate_limit():
    """每个用例前清空限流计数，避免跨用例/跨演示脚本累积触发 429。"""
    try:
        from app.core.container import _make_cache
        _make_cache().clear_prefix("rate:")
    except Exception:
        pass  # Redis 不可用时由具体用例自行失败/跳过


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def admin_headers():
    """R01 系统管理员（后端全范围标记）。"""
    return {"Authorization": "Bearer " + issue_token("chenlx", "R01", 1)}


@pytest.fixture
def sales_headers():
    """R02 销售总监（D04/W03/E004，与 erp_wo_byproduct 锚点匹配）。"""
    return {"Authorization": "Bearer " + issue_token("wanghy", "R02", 2)}
