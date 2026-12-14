"""DI 容器 / composition root（09 §3.2，X-10 FastAPI Depends 自建 DI）。

唯一把抽象绑定到具体实现的地方：
- 业务代码不得读 ERP_GATEWAY / ACTIVE_INDEX_SLOT（工厂内部读）；
- Controller 通过 Depends(get_xxx_service) 拿抽象接口（函数签名不出现具体类名）；
- 请求级共享 sys/erp 两个同步 Session（R-30），应用级单例：Gateway / Embedding /
  Vector / Cache / LLM / Rerank；
- 切换 IErpGateway（db↔http）、IEmbeddingClient（A↔B）只改本文件的工厂。

服务装配函数工厂返回 Protocol 类型，Controller 只看到 I*Service 抽象。
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from app.core.config import get_settings
from app.core.scope_resolver import ScopeResolver


# ---------------------------------------------------------------------------
# 应用级单例（lru_cache）：无状态、可跨请求复用
# ---------------------------------------------------------------------------
def _make_cache():
    from app.dao.repositories.cache import RedisCacheRepository
    return RedisCacheRepository()


def _make_vector():
    from app.dao.repositories.vector import MilvusVectorRepository
    return MilvusVectorRepository()


def _make_llm():
    from app.dao.clients.llm import LLMClient
    from app.core.config import get_settings
    s = get_settings()
    return LLMClient() if s.llm_base_url and s.llm_model else _NoOpLLM()


class _NoOpLLM:
    """无 LLM 配置时的离线占位（X-06 模型未定；不编造业务数据）。"""
    def complete(self, prompt, timeout_ms=0):
        from app.contracts.dto import LLMResult
        return LLMResult(content="", model="noop", usage={}, finish_reason="stop")


def _make_embedding():
    from app.dao.clients.embedding import EmbeddingClient, HashEmbeddingFallback
    s = get_settings()
    slot = s.active_index_slot
    model = s.embedding_a_model if slot == "A" else s.embedding_b_model
    if s.embedding_base_url:
        # 用 .env 配置的超时（本地 CPU 跑 bge-m3 约 19s，默认 10s 会误判为数据源不可用）。
        return EmbeddingClient(model=model, timeout_ms=s.embedding_timeout * 1000)
    return HashEmbeddingFallback()  # 离线确定性占位（仅管道/单测，不承诺语义）


def _make_rerank():
    from app.dao.clients.rerank import NoOpRerankClient
    return NoOpRerankClient()


def _make_gateway():
    from app.dao.erp_gateway.factory import make_erp_gateway
    return make_erp_gateway()


# ---------------------------------------------------------------------------
# 请求级 Session（FastAPI Depends generator）
# ---------------------------------------------------------------------------
def get_sys_session() -> Iterator:
    from app.dao.database import get_sys_session_factory
    session = get_sys_session_factory()()
    try:
        yield session
    finally:
        session.close()


def get_erp_session() -> Iterator:
    from app.dao.database import get_erp_session_factory
    session = get_erp_session_factory()()
    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 仓储工厂（请求级，共享 Session）
# ---------------------------------------------------------------------------
def make_user_repo(session):
    from app.dao.repositories.mysql import UserRepository
    return UserRepository(session)


def make_role_repo(session):
    from app.dao.repositories.mysql import RoleRepository
    return RoleRepository(session)


def make_perm_repo(session):
    from app.dao.repositories.mysql import PermissionRepository
    return PermissionRepository(session)


def make_scope_repo(session):
    from app.dao.repositories.mysql import DataScopeRepository
    return DataScopeRepository(session)


def make_session_repo(session):
    from app.dao.repositories.mysql import SessionRepository
    return SessionRepository(session)


def make_tool_repo(session):
    from app.dao.repositories.mysql import ToolRepository
    return ToolRepository(session)


def make_audit_repo(session):
    from app.dao.repositories.mysql import AuditRepository
    return AuditRepository(session)


def make_kb_repo(session):
    from app.dao.repositories.mysql import KbRepository
    return KbRepository(session)


def make_watermark_repo(session):
    from app.dao.repositories.mysql import WatermarkRepository
    return WatermarkRepository(session)


def make_config_repo(session):
    from app.dao.repositories.mysql import ConfigRepository
    return ConfigRepository(session)


def make_feedback_repo(session):
    from app.dao.repositories.mysql import FeedbackRepository
    return FeedbackRepository(session)


def make_write_repo(session):
    from app.dao.repositories.mysql import WriteRequestRepository
    return WriteRequestRepository(session)


def make_idem_repo(session):
    from app.dao.repositories.mysql import IdempotencyRepository
    return IdempotencyRepository(session)


# ---------------------------------------------------------------------------
# Service 工厂（供 Controller Depends；返回抽象接口）
# 实际 Depends 绑定在 controller 层按签名注入 Session，这里只做装配。
# ---------------------------------------------------------------------------
def build_audit_service(sys_session):
    from app.services.audit import AuditService
    return AuditService(make_audit_repo(sys_session))


def build_auth_service(sys_session):
    from app.services.auth import AuthService
    return AuthService(
        user_repo=make_user_repo(sys_session),
        session_repo=make_session_repo(sys_session),
        cache_repo=_make_cache(),
    )


def build_admin_service(sys_session):
    from app.services.admin import AdminService
    return AdminService(
        user_repo=make_user_repo(sys_session),
        role_repo=make_role_repo(sys_session),
        perm_repo=make_perm_repo(sys_session),
        scope_repo=make_scope_repo(sys_session),
    )


def build_scope_resolver(sys_session):
    return ScopeResolver(make_scope_repo(sys_session))


def build_tool_service(sys_session, audit, scope_resolver):
    from app.services.tool import ToolService
    return ToolService(gateway=_make_gateway(), audit_service=audit, scope_resolver=scope_resolver)


def build_write_service(sys_session, audit, scope_resolver):
    from app.services.write import WriteService
    return WriteService(
        write_repo=make_write_repo(sys_session), idem_repo=make_idem_repo(sys_session),
        gateway=_make_gateway(), audit_service=audit, scope_resolver=scope_resolver,
    )


def build_index_service(sys_session, audit):
    from app.services.index import IndexService
    return IndexService(
        watermark_repo=make_watermark_repo(sys_session),
        cache_repo=_make_cache(), audit_service=audit,
        kb_repo=make_kb_repo(sys_session),
        vector_repo=_make_vector(), embedding=_make_embedding(),
    )


# 一期种子知识库覆盖的业务域（与 seed_kb_vectors.py 一致；R-08 业务域级权限）。
# 聊天链路跨全部域检索：Principal 无单一 domain 字段，问题可能指向任意域文档。
KB_DOMAINS = ("purchase", "stock", "workorder", "sale", "finance", "hr")


def _index_ctx(user_id: int, domain: str = "purchase"):
    from app.contracts.dto import IndexContext
    s = get_settings()
    slot = s.active_index_slot
    model = s.embedding_a_model if slot == "A" else s.embedding_b_model
    return IndexContext(
        index_slot=slot, embedding_model=model,
        collection_name=f"kb_{domain}_{slot}", domain=domain,
    )


def _index_ctx_all(user_id: int):
    """聊天链路用：一次返回全部业务域的 IndexContext，由 KbService 跨域合并召回。"""
    return [_index_ctx(user_id, d) for d in KB_DOMAINS]


def build_kb_service(sys_session):
    from app.services.kb import KbService
    return KbService(
        kb_repo=make_kb_repo(sys_session), cache_repo=_make_cache(),
        vector_repo=_make_vector(), embedding=_make_embedding(),
        llm=_make_llm(), rerank=_make_rerank(),
    )


def erp_gateway():
    """获取 ERP 网关单例（供 Controller 经 core 中转，不直接 import dao）。"""
    return _make_gateway()


def erp_sim_query(erp_session, tool_name: str, params: dict, scope, trace_id: str):
    """M13-03：erp-sim 内部查询（复用 query_engine，db/http 同源）。"""
    from app.dao.erp_gateway.query_engine import query
    return query(erp_session, tool_name, params, scope, trace_id)


def erp_sim_write(erp_session, tool_name: str, payload: dict, scope, tx):
    """M13-05：erp-sim 内部写入（复用 write_engine）。"""
    from app.dao.erp_gateway.write_engine import execute_write
    return execute_write(erp_session, tool_name, payload, scope, tx)


def erp_sim_reverse(erp_session, bill_no: str, reversal_type: str, tx, tool_name: str | None = None):
    from app.dao.erp_gateway.write_engine import execute_reversal
    return execute_reversal(erp_session, bill_no, reversal_type, tx, tool_name=tool_name)


def erp_sim_dict(erp_session, dict_type: str):
    from app.dao.erp_gateway.dict_data import DICT_BUILDERS
    builder = DICT_BUILDERS.get(dict_type)
    return builder(erp_session) if builder else []


def erp_sim_health() -> dict:
    return {"status": "ok", "gateway_mode": get_settings().erp_gateway,
            "tables": 53, "internal_only": True}


def scope_from_headers(headers) -> object:
    """从内部可信 X-Scope-* 头构造 DataScope（仅 M13 内部通道，NULL=None 不限制）。"""
    from app.contracts.dto import DataScope
    from app.core.scope_resolver import full_access_scope
    if headers.get("X-Scope-All") == "1":
        return full_access_scope()
    return DataScope(
        business_type="all",
        scope_dept_code=headers.get("X-Scope-Dept"),
        scope_wh_code=headers.get("X-Scope-Wh"),
        scope_emp_code=headers.get("X-Scope-Emp"),
    )


def tool_columns(tool_name: str) -> list[str]:
    """只读工具返回列定义（M05-02）：经 core 中转，Controller 不 import dao。"""
    from app.contracts.tool_catalog import TOOL_BY_NAME
    from app.dao.repositories.model_map import columns_of, model_for_tool
    spec = TOOL_BY_NAME.get(tool_name)
    model = model_for_tool(tool_name) if spec else None
    return sorted(columns_of(model)) if model else []


def build_kb_document(sys_session, doc_id: str, payload: dict, principal):
    """登记知识库文档元数据（Controller 不 import dao）。"""
    from app.dao.models.kb import SysKbDocument
    row = SysKbDocument(
        doc_id=doc_id, title=payload.get("title", "未命名"),
        domain=payload.get("domain", "purchase"), doc_type=payload.get("doc_type"),
        file_name=payload.get("file_name"), source_url=payload.get("source_url"),
        cur_version=payload.get("cur_version", "V1.0"), chunk_count=0,
        index_status="pending", perm_domain=payload.get("perm_domain"),
        status=1, creator=principal.username,
    )
    sys_session.add(row)
    sys_session.flush()
    return row


def build_captcha():
    """生成验证码（X-22）：返回 (captcha_id, data:image)。"""
    import uuid
    from app.core.security import generate_captcha
    token = uuid.uuid4().hex
    text, image = generate_captcha()
    _make_cache().save_captcha(token, text, get_settings().captcha_ttl)
    return token, image


def build_chat_services(sys_session):
    """返回 (chat_service, orchestrator)。编排图在 Service 层内部组装。"""
    from app.services.chat import ChatService, Orchestrator
    from app.services.graphs.chat_graph import ChatGraph
    from app.services.tool import ToolService
    from app.services.kb import KbService

    audit = build_audit_service(sys_session)
    scope = build_scope_resolver(sys_session)
    tool = ToolService(gateway=_make_gateway(), audit_service=audit, scope_resolver=scope)
    kb = KbService(
        kb_repo=make_kb_repo(sys_session), cache_repo=_make_cache(),
        vector_repo=_make_vector(), embedding=_make_embedding(),
        llm=_make_llm(), rerank=_make_rerank(),
    )
    graph = ChatGraph(
        tool_service=tool, kb_service=kb, llm=_make_llm(), cache_repo=_make_cache(),
        embedding=_make_embedding(), index_ctx_builder=lambda principal: _index_ctx_all(principal.user_id),
        audit_service=audit,
    )
    orch = Orchestrator(graph=graph, scope_resolver=scope)
    chat = ChatService(cache_repo=_make_cache(), audit_service=audit, orchestrator=orch)
    return chat, orch


__all__ = [
    "get_sys_session", "get_erp_session",
    "build_audit_service", "build_auth_service", "build_admin_service",
    "build_scope_resolver", "build_tool_service", "build_write_service",
    "build_index_service", "build_kb_service", "build_chat_services",
    "_index_ctx",
]
