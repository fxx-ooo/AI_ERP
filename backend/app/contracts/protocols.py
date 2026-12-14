"""层间接口契约（T5 框架第 2 份产出物 · C = 接口）。

设计依据：09 §4.1~§4.4「层间接口签名（契约规格，非实现）」。
红线（09 §4.2 / §4.4）：
- 全部方法均为 async（纯计算工具除外），返回统一 DTO；异常统一抛 AppError（§11.2），
  不在签名里返回错误码。
- Controller 只依赖 I*Service；Service 只依赖 I*Repository / IErpGateway / I*Client；
  本模块是这些依赖的唯一抽象来源，实现类不得被上层直接 import。
- Principal / DataScope 不得序列化进 Prompt、SSE 帧或前端响应；
  DataScope 仅允许出现在 Controller→Service→DAO 内部调用与 Gateway→erp-sim 的 X-Scope-* 头。
- 跨层 DTO 只在 contracts/dto.py 定义（09 §4.4），本模块只做 TYPE_CHECKING 前向引用，
  因此本文件在 dto.py 尚未落盘时也可独立编译与导入；dto.py 落盘后类型检查自动生效。

变更纪律：本文件的签名是 09 §4.2/§4.3 的逐行映射，不新增、不合并、不重命名。
任何签名改动必须先改 09 文档并经用户裁决（签名一致性自检表 §4.4）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, AsyncIterator, Protocol, TypeVar

if TYPE_CHECKING:  # 仅类型检查期引用；运行期不依赖 dto.py，避免提前耦合未落盘的 DTO 模块
    from app.contracts.dto import (
        AuditEvent,
        AuditLogVO,
        AuditQuery,
        BillVO,
        ChunkVector,
        Citation,
        DataScope,
        DataScopeVO,
        DocumentVO,
        HealthVO,
        Hit,
        IdemLease,
        IndexContext,
        IndexStatusVO,
        LLMResult,
        MessageVO,
        OrchestrationResult,
        Page,
        PageQuery,
        ParamSchema,
        Principal,
        PromptBundle,
        QueryResult,
        ResetReceipt,
        ReverseResult,
        ReversalVO,
        SSEFrame,
        SessionVO,
        SwitchResult,
        TaskVO,
        TokenPair,
        ToolCall,
        ToolDescriptor,
        TxContext,
        UserVO,
        WatermarkVO,
        WriteCommand,
        WriteExecResult,
        WriteRequestVO,
    )

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Service 抽象接口（09 §4.2）：Controller 只能看到这些
# ---------------------------------------------------------------------------


class IAuthService(Protocol):
    async def login(self, username: str, password: str, captcha: str | None) -> TokenPair: ...

    async def demo_login(self, username: str) -> TokenPair: ...

    async def logout(self, principal: Principal) -> None: ...

    async def change_password(self, principal: Principal, old_pwd: str, new_pwd: str) -> None: ...

    async def reset_password(self, admin: Principal, user_id: int, channel: str) -> ResetReceipt: ...

    async def me(self, principal: Principal) -> UserVO: ...


class IChatService(Protocol):
    async def create_session(self, principal: Principal, title: str | None) -> SessionVO: ...

    async def list_sessions(self, principal: Principal, page: PageQuery) -> Page[SessionVO]: ...

    async def get_session(self, principal: Principal, session_id: str) -> SessionVO | None: ...

    async def delete_session(self, principal: Principal, session_id: str) -> bool: ...

    async def send(
        self, principal: Principal, session_id: str, content: str
    ) -> AsyncIterator[SSEFrame]: ...

    async def history(self, principal: Principal, session_id: str) -> list[MessageVO]: ...


class IAgentOrchestrator(Protocol):
    async def run(
        self, principal: Principal, session_id: str, content: str
    ) -> OrchestrationResult: ...
    # 一期单 Agent；二期 delegate() 扩展位，签名预留不改 Controller（09 §4.2）。
    # 预留位不写占位方法：没有第二个真实使用者，禁止提前抽象（fxx 执行规范 §3）。


class IToolService(Protocol):
    async def list_tools(self, principal: Principal, domain: str | None) -> list[ToolDescriptor]: ...

    async def get_schema(self, principal: Principal, tool_name: str) -> ParamSchema: ...

    async def execute_query(self, call: ToolCall, scope: DataScope) -> QueryResult: ...


class IWriteService(Protocol):
    async def preview(self, call: ToolCall, idem_key: str) -> WriteRequestVO: ...

    async def confirm(self, principal: Principal, req_no: str) -> WriteRequestVO: ...

    async def cancel(self, principal: Principal, req_no: str) -> WriteRequestVO: ...

    async def execute(self, principal: Principal, req_no: str) -> WriteRequestVO: ...

    async def reverse(self, principal: Principal, req_no: str, reason: str) -> ReversalVO: ...


class IKbService(Protocol):
    async def ingest(
        self, principal: Principal, doc: DocumentVO, index_ctx: IndexContext
    ) -> TaskVO: ...

    async def retrieve(
        self, principal: Principal, question: str, index_ctx: IndexContext | list[IndexContext]
    ) -> list[Citation]: ...

    async def retrieve_rag(
        self, principal: Principal, question: str,
        index_ctx: IndexContext | list[IndexContext], top_k: int = 5,
    ) -> tuple[list[Citation], list[Hit]]: ...

    async def retrieve_hits(
        self, principal: Principal, question: str, index_ctx: IndexContext | list[IndexContext],
        top_k: int = 5,
    ) -> dict: ...

    async def rebuild(self, principal: Principal, doc_id: str, version: str) -> TaskVO: ...

    async def ingest_init(
        self, principal: Principal, doc_id: str, batch_size: int, index_ctx: IndexContext
    ) -> TaskVO: ...

    async def ingest_step(self, task_id: str) -> TaskVO: ...

    async def ingest_poll(self, task_id: str) -> TaskVO: ...

    async def ingest_cancel(self, task_id: str) -> TaskVO: ...


class IIndexService(Protocol):
    async def status(self, domain: str) -> IndexStatusVO: ...

    async def switch(self, principal: Principal, target_slot: str, force: bool) -> SwitchResult: ...

    async def watermark(self, domain: str, slot: str) -> WatermarkVO: ...

    async def rebuild(self, principal: Principal, domain: str, slot: str) -> TaskVO: ...


class IAuditService(Protocol):
    async def record(self, event: AuditEvent) -> None: ...

    async def query(self, principal: Principal, cond: AuditQuery) -> Page[AuditLogVO]: ...

    async def export(self, principal: Principal, fmt: str, filters: dict) -> dict: ...


class IAdminService(Protocol):
    async def save_data_scope(self, admin: Principal, scope: DataScope) -> DataScopeVO: ...

    async def list_users(self, admin: Principal, page: PageQuery) -> Page[UserVO]: ...


# ---------------------------------------------------------------------------
# DAO 抽象接口（09 §4.3）：Service 只能看到这些
# ---------------------------------------------------------------------------


class IErpGateway(Protocol):
    """2026-12-08 C 方案：db / http 两实现必须同参同结果（契约测试 M13-08）。"""

    async def query(
        self, tool_name: str, params: dict, scope: DataScope, trace_id: str
    ) -> QueryResult: ...

    async def write(
        self,
        tool_name: str,
        payload: dict,
        scope: DataScope,
        idem_key: str,
        tx: TxContext,
    ) -> WriteExecResult: ...

    async def reverse(
        self, bill_no: str, reversal_type: str, tx: TxContext,
        *, tool_name: str | None = None,
    ) -> ReverseResult: ...

    async def get_bill(self, bill_type: str, bill_no: str, scope: DataScope) -> BillVO: ...

    # 方法名 `dict` 与内建同名，按 09 §4.3 原样保留，不重命名（签名一致性优先）。
    async def dict(self, dict_type: str, scope: DataScope | None) -> list[dict]: ...

    async def health(self) -> HealthVO: ...


class IWriteRepository(Protocol):
    async def create_request(self, cmd: WriteCommand) -> WriteRequestVO: ...

    async def transition(
        self, req_no: str, from_status: str, to_status: str
    ) -> WriteRequestVO: ...

    async def snapshot(self, req_no: str) -> dict: ...

    async def save_approval(
        self, req_no: str, result: str, approver: Principal
    ) -> None: ...

    async def save_reversal(
        self, req_no: str, snapshot: dict, reason: str
    ) -> ReversalVO: ...


class IIdempotencyRepository(Protocol):
    async def acquire(
        self, idem_key: str, payload_hash: str, user_id: int
    ) -> IdemLease: ...

    async def commit(self, idem_key: str, result_ref: str) -> None: ...

    async def release(self, idem_key: str) -> None: ...


class IVectorRepository(Protocol):
    async def upsert(self, ctx: IndexContext, chunks: list[ChunkVector]) -> None: ...

    async def hybrid_search(
        self, ctx: IndexContext, dense: list[float], sparse: dict, top_k: int
    ) -> list[Hit]: ...

    async def delete_by_doc(self, ctx: IndexContext, doc_id: str, version: str) -> None: ...


class ICacheRepository(Protocol):
    async def get_vector(self, key: str) -> list[float] | None: ...

    async def set_vector(self, key: str, vec: list[float], ttl: int) -> None: ...

    async def get_context(self, session_id: str) -> list[MessageVO]: ...

    async def append_context(
        self, session_id: str, msg: MessageVO, max_turns: int
    ) -> None: ...

    async def incr_rate(self, bucket: str) -> int: ...


class ILLMClient(Protocol):
    async def complete(self, prompt: PromptBundle, timeout_ms: int) -> LLMResult: ...


class IEmbeddingClient(Protocol):
    async def embed(self, texts: list[str], timeout_ms: int) -> list[list[float]]: ...


class IRerankClient(Protocol):
    async def rerank(self, query: str, hits: list[Hit], top_k: int) -> list[Hit]: ...


# 09 §4.3 尾注：IAuditRepository / IUserRepository / IRoleRepository /
# IDataScopeRepository / IKbRepository / IWatermarkRepository / IToolRepository /
# IConfigRepository 的方法形态同构（get/list/insert/update/soft_delete），
# 文档明确「不逐一展开，T3 按 05 DDL 逐表生成」——本轮不提前抽象（fxx 执行规范 §3）。
