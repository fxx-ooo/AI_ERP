"""跨层 DTO 单一真源（T5 框架第 5 份产出物）。

设计依据：08 §2.7 核心 DTO、08 各模块 JSON 示例、09 §4.1 内部态 DTO。
用户裁决（2026-12-08）：字段来源=「文档提取 + 空壳」，基类=「统一 pydantic BaseModel」。

字段来源标记：
- [08 §2.7] / [09 §4.1]：权威字段表，逐字照抄；
- [08 示例]：从对应模块的合法 JSON 请求/响应示例提取，来源行号见类注释；
- [自定义]：08/09 只有类型名、无权威字段表。2026-12-08 用户授权「空壳先自定义，
  加注释，后续有变更再改」。此类字段均基于文档线索（JSON 示例 / 09 叙述 / 数据库 DDL）
  推断，注释注明依据；属可变更契约，改动不需升文档版本，但须保留依据注释。

红线：Principal / DataScope 不得序列化进 Prompt、SSE 帧或前端响应（09 §4.1）。
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field, RootModel

T = TypeVar("T")


# ---------------------------------------------------------------------------
# 内部态 DTO（09 §4.1）—— 只走 Controller→Service→DAO，绝不进 LLM
# ---------------------------------------------------------------------------


class Principal(BaseModel):
    """[09 §4.1] Controller 鉴权后生成，向下传递但绝不进 LLM。"""

    user_id: int
    username: str
    role_codes: list[str] = Field(default_factory=list)
    perm_codes: list[str] = Field(default_factory=list)
    token_version: int
    session_id: str
    trace_id: str


class DataScope(BaseModel):
    """[09 §4.1] L2 注入唯一来源；NULL 维度=不限制（A3），不返回范围值。"""

    business_type: str
    scope_dept_code: str | None = None
    scope_wh_code: str | None = None
    scope_emp_code: str | None = None
    scope_values: dict[str, Any] | None = None
    combine_rule: str = "intersect"


class ToolCall(BaseModel):
    """[09 §4.1] L1 校验后的工具调用对象；params 只含纯业务条件。"""

    tool_name: str
    params: dict[str, Any]
    principal: Principal
    trace_id: str


class WriteCommand(BaseModel):
    """[09 §4.1] 写操作事务输入。"""

    tool_name: str
    payload: dict[str, Any]
    preview: Any
    preview_hash: str
    idem_key: str
    principal: Principal


class IndexContext(BaseModel):
    """[09 §4.1] 双索引 + 缓存 key 的统一上下文。"""

    index_slot: str
    embedding_model: str
    collection_name: str
    domain: str


class TxContext(BaseModel):
    """[自定义] Service 统一事务上下文（09 §4.3 签名出现，X-09 统一事务边界）。

    依据：09 §5.5 / §10.5（gateway=db 走真事务、=http 走 erp-sim 事务+幂等补偿）；
    M06-05 出参含 tx_id（08 行 2169）；幂等键来自 IErpGateway.write 的 idem_key 入参。
    内部态，绝不进 Prompt / SSE / 前端响应。字段后续如有变更直接改本类并更新注释。
    """

    tx_id: str                    # 事务标识，对应 M06-05 出参 tx_id
    gateway_mode: str = "db"      # db=本地真事务 / http=erp-sim 事务+幂等补偿
    idem_key: str | None = None   # 关联幂等键（同一写请求的唯一键）
    trace_id: str | None = None   # 链路追踪ID
    started_at: str | None = None # 事务开启时间（ISO8601）


# ---------------------------------------------------------------------------
# 核心 DTO（08 §2.7）—— 跨模块复用结构
# ---------------------------------------------------------------------------


class UserVO(BaseModel):
    """[08 §2.7] 不含 pwd_hash / token_version。"""

    id: int
    username: str
    real_name: str | None = None
    emp_code: str | None = None
    dept_code: str | None = None
    post_code: str | None = None
    phone: str | None = None
    email: str | None = None
    status: int
    must_change_pwd: bool = False
    last_login_at: str | None = None
    roles: list[str] = Field(default_factory=list)
    created_at: str | None = None


class RoleVO(BaseModel):
    """[08 §2.7]"""

    id: int
    role_code: str
    role_name: str
    post_code: str | None = None
    is_builtin: int = 0
    data_scope_level: str | None = None
    status: int
    perm_codes: list[str] = Field(default_factory=list)


class PermissionVO(BaseModel):
    """[08 §2.7]"""

    id: int
    perm_code: str
    perm_name: str
    tool_name: str | None = None
    domain: str | None = None
    perm_type: str
    is_write: int = 0


class DataScopeVO(BaseModel):
    """[08 §2.7]"""

    id: int
    user_id: int
    business_type: str
    scope_dept_code: str | None = None
    scope_wh_code: str | None = None
    scope_emp_code: str | None = None
    scope_values: dict[str, Any] | None = None
    combine_rule: str = "intersect"
    source: str | None = None
    status: int = 1


class SessionVO(BaseModel):
    """[08 §2.7]"""

    session_id: str
    title: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    message_count: int = 0
    status: str | None = None


class MessageVO(BaseModel):
    """[08 §2.7] role = user / assistant。"""

    message_id: str
    session_id: str
    role: str
    content: str
    intent_type: str | None = None
    tool_name: str | None = None
    sources: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str | None = None
    feedback: dict[str, Any] | None = None


class ToolDescriptor(BaseModel):
    """[08 §2.7] param_schema 内容以 05 sys_tool_registry.param_schema 为准。"""

    tool_name: str
    tool_name_cn: str | None = None
    domain: str
    tool_category: str | None = None
    perm_code: str | None = None
    description: str | None = None
    param_schema: dict[str, Any] = Field(default_factory=dict)
    require_confirm: bool = False
    require_approval: bool = False
    allow_reversal: bool = False
    phase: str | None = None
    status: int = 1


class QueryResult(BaseModel):
    """[08 §2.7] scope_applied 仅布尔标识已过滤，不返回范围值。"""

    tool_name: str
    columns: list[Any] = Field(default_factory=list)
    rows: list[Any] = Field(default_factory=list)
    total: int = 0
    data_time: str | None = None
    jumps: list[Any] = Field(default_factory=list)
    scope_applied: bool = False
    trace_id: str | None = None


class WriteRequestVO(BaseModel):
    """[08 §2.7]"""

    req_no: str
    tool_name: str
    domain: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    preview: Any = None
    status: str
    confirm_expire_at: str | None = None
    approved_at: str | None = None
    executed_at: str | None = None
    erp_bill_no: str | None = None
    fail_reason: str | None = None
    idem_key: str | None = None


class DocumentVO(BaseModel):
    """[08 §2.7]"""

    doc_id: str
    title: str
    domain: str
    doc_type: str | None = None
    file_name: str | None = None
    file_size: int | None = None
    cur_version: str
    chunk_count: int = 0
    index_status: str | None = None
    perm_domain: str | None = None
    status: int = 1
    created_at: str | None = None


class ChunkVO(BaseModel):
    """[08 §2.7]"""

    chunk_id: str
    doc_id: str
    version: str
    domain: str
    chapter: str | None = None
    seq_no: int
    content: str
    content_hash: str | None = None
    token_count: int | None = None
    index_a_status: str | None = None
    index_b_status: str | None = None


class AuditLogVO(BaseModel):
    """[08 §2.7]"""

    id: int
    username: str | None = None
    event_type: str
    action: str
    tool_name: str | None = None
    target_type: str | None = None
    target_id: str | None = None
    request_summary: str | None = None
    result: str
    deny_reason: str | None = None
    perm_layer: str | None = None
    response_ms: int | None = None
    trace_id: str | None = None
    event_time: str | None = None


class TaskVO(BaseModel):
    """[08 §2.7] 长任务 Init/Step/Poll/Cancel 统一契约。"""

    task_id: str
    task_type: str
    status: str
    processed: int = 0
    total: int = 0
    percent: float = 0.0
    has_more: bool = False
    message: str | None = None
    errors: list[Any] = Field(default_factory=list)
    created_at: str | None = None
    expire_at: str | None = None


class Page(BaseModel, Generic[T]):
    """[08 §2.7] 列表接口统一分页结构。"""

    items: list[T] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20
    has_more: bool = False


# ---------------------------------------------------------------------------
# 从 08 各模块 JSON 示例提取的 DTO
# ---------------------------------------------------------------------------


class TokenPair(BaseModel):
    """[08 示例·M01-02] 登录出参（08 行 376 / 502）。"""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int = 28800
    token_version: int
    user: UserVO
    must_change_pwd: bool = False


class ParamSchema(RootModel[dict[str, Any]]):
    """[05 sys_tool_registry.param_schema / 08 M04-03] JSON Schema 容器。

    内容为标准 JSON Schema（required / enum / default / properties），是动态结构，
    不在此逐字段展开；用 RootModel 满足「统一 pydantic 载体」且不编造字段。
    """


class PageQuery(BaseModel):
    """[08 §2.2] 分页入参（U-05：默认 20 / 最大 100）。"""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: str | None = None
    sort_order: str | None = None


class SSEFrame(BaseModel):
    """[08 §2.4 / M03.JSON] 帧 data 结构；event ∈ intent/result/write_preview/sources/error/done。"""

    event: str
    data: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    """[08 示例·M03-04 sources] RAG 溯源 Top-K=5（R-19）。"""

    doc_id: str
    version: str | None = None
    chapter: str | None = None
    chunk_id: str | None = None
    score: float | None = None


class Hit(BaseModel):
    """[08 示例·M07-12] 检索命中项（08 行 2654）。"""

    chunk_id: str
    doc_id: str
    version: str | None = None
    chapter: str | None = None
    content: str | None = None
    score: float | None = None
    dense_score: float | None = None
    sparse_score: float | None = None


class ReversalVO(BaseModel):
    """[08 示例·M06-06] 撤销/冲销出参（08 行 2170）。"""

    req_no: str
    reversal_status: str
    reverse_bill_no: str | None = None
    reversed_at: str | None = None


class AuditQuery(BaseModel):
    """[08 示例·M10-01] 审计日志查询入参（08 行 3634）。"""

    page: int = 1
    page_size: int = 20
    user_id: int | None = None
    username: str | None = None
    event_type: str | None = None
    action: str | None = None
    tool_name: str | None = None
    result: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    trace_id: str | None = None


class WatermarkVO(BaseModel):
    """[08 示例·M08-01] 索引水位项（08 行 3106）。"""

    domain: str
    index_slot: str
    embedding_model: str | None = None
    collection_name: str | None = None
    watermark: str | None = None
    last_synced_at: str | None = None
    pending_count: int = 0
    is_active: bool = False
    switch_allowed: bool = False
    last_switch_at: str | None = None


class IndexStatusVO(BaseModel):
    """[08 示例·M08-01 子集] 单域索引状态；完整水位见 WatermarkVO。"""

    domain: str
    index_slot: str
    embedding_model: str | None = None
    collection_name: str | None = None
    is_active: bool = False
    switch_allowed: bool = False


class SwitchResult(BaseModel):
    """[08 示例·M08-02] 索引切换出参（08 行 3107）。"""

    active_slot: str
    switched_at: str | None = None
    embedding_model: str | None = None


class HealthVO(BaseModel):
    """[08 示例·M13-01] ERP 模拟路由健康检查（08 行 4205）。"""

    status: str
    gateway_mode: str
    tables: int = 0
    internal_only: bool = True


class WriteExecResult(BaseModel):
    """[08 示例·M13-05] 写工具落库结果（08 行 4311）。"""

    req_no: str
    erp_bill_no: str | None = None
    affected_tables: list[str] = Field(default_factory=list)
    rows: int = 0
    tx_id: str | None = None


# ---------------------------------------------------------------------------
# 以下 DTO 早期仅有类型名；字段口径已按 08/09 文档线索与数据库 DDL 补全
# （[自定义] 契约，2026-12-08 用户授权，改动保留依据注释即可）。
# ---------------------------------------------------------------------------


class ResetReceipt(BaseModel):
    """[自定义] M01-05 管理员重置密码回执。

    依据：08 行 593-595 响应示例 {reset, must_change_pwd, delivery_status}。
    安全红线 T-12：响应永不返回明文密码，delivery_channel 仅表达线下转交状态。
    """

    reset: bool                          # 是否重置成功
    must_change_pwd: bool = True         # 首次登录强制改密
    delivery_status: str | None = None   # 线下安全通道转交状态（如 sent），不携带任何明文


class OrchestrationResult(BaseModel):
    """[自定义] 09 §4.2 IAgentOrchestrator.run 返回（单 Agent 一轮编排结果）。

    依据：08 行 1263/1273 SSE done 帧 {message_id, usage, response_ms}；
    09 §7 编排链路产出 answer + sources。usage 结构同 done 帧
    {prompt_tokens, completion_tokens}。后续如需携带工具调用链再扩。
    """

    message_id: str                          # 助手消息ID，对应 done 帧 message_id
    answer: str = ""                         # 最终回答文本
    sources: list[Citation] = Field(default_factory=list)  # RAG 溯源 Top-K
    usage: dict[str, int] = Field(default_factory=dict)    # {prompt_tokens, completion_tokens}
    response_ms: int | None = None           # 本轮响应耗时，对应 done 帧 response_ms


class AuditEvent(BaseModel):
    """[自定义] 09 §4.2 IAuditService.record 入参（审计事件，落 sys_audit_log）。

    依据：08 §2.7 AuditLogVO 字段集 + 01_schema_system.sql sys_audit_log DDL（行 220-253）。
    仅含调用方提供的事件要素；id / event_time / is_deleted 由 DAO 落库时生成，不入参。
    request_summary 必须是已脱敏文本（X-20 / T-27 越权仅留痕）。
    """

    user_id: int | None = None            # 操作用户ID（未登录事件为 NULL）
    username: str | None = None           # 操作账号快照
    session_id: int | None = None
    event_type: str                       # login/logout/query/write/approval/reversal/deny...
    action: str                           # 操作描述
    tool_name: str | None = None
    target_type: str | None = None        # erp_bill/kb_doc/role/user/config
    target_id: str | None = None
    request_summary: str | None = None    # 已脱敏的请求摘要
    result: str = "success"               # success/fail/denied
    deny_reason: str | None = None
    perm_layer: str | None = None         # L1/L2/L3/L4/L5 拦截层
    response_ms: int | None = None
    client_ip: str | None = None
    trace_id: str | None = None


class BillVO(BaseModel):
    """[自定义] 09 §4.3 IErpGateway.get_bill 返回（M09-01/M13-04 单据详情）。

    依据：08 行 3318-3346 M09-01 响应示例 {bill_type, bill_no, main, details,
    data_time, jumps}。main 为主表字段字典、details 为明细行列表，字段随 bill_type
    变化（采购/入库/发票…），故以 dict 承载不展开，specific 列由 ERP 库 DDL 定义。
    """

    bill_type: str                                       # po / receive / invoice ...
    bill_no: str                                         # 单据号
    main: dict[str, Any] = Field(default_factory=dict)   # 主表字段
    details: list[dict[str, Any]] = Field(default_factory=list)  # 明细行
    data_time: str | None = None                         # 数据更新时间
    jumps: list[dict[str, Any]] = Field(default_factory=list)    # 单据跳转（M09）


class ReverseResult(BaseModel):
    """[自定义] 09 §4.3 IErpGateway.reverse 返回（ERP 层单据冲销/撤销结果）。

    依据：01_schema_system.sql sys_write_reversal DDL（行 426-448）+
    M06-06 撤销出参（08 行 2170）。与 Service 层 ReversalVO 区分：本类承载 ERP
    网关执行结果，reversal_type 见 U-18 枚举（reverse/cancel_bill）。
    """

    req_no: str                              # 原申请单号
    reversal_type: str = "reverse"           # reverse 冲销 / cancel_bill 撤销
    reversal_status: str = "pending"         # pending/success/failed
    reverse_bill_no: str | None = None       # 反向单据号
    fail_reason: str | None = None           # 失败原因
    reversed_at: str | None = None           # 完成时间


class IdemLease(BaseModel):
    """[自定义] 09 §4.3 IIdempotencyRepository.acquire 返回（幂等租约）。

    依据：01_schema_system.sql sys_idempotency_key DDL（行 450-470）。
    acquire 命中 in_progress 租约即返回本对象；commit 写 result_ref、release 删除。
    acquired=False 表示未抢到锁（由调用方抛 5002 IdempotencyError）。
    """

    idem_key: str
    acquired: bool = True              # 是否成功抢到租约
    status: str = "in_progress"        # in_progress/done/failed
    payload_hash: str | None = None    # 参数 hash（同键不同参应拒绝）
    result_ref: str | None = None      # 首次执行结果引用
    expire_at: str | None = None       # 租约过期时间（ISO8601）


class ChunkVector(BaseModel):
    """[自定义] 09 §4.3 IVectorRepository.upsert 入参（待写入 Milvus 的切片向量）。

    依据：01_schema_system.sql sys_kb_chunk DDL（行 303-332）元数据 + 09 §7.1 摄取
    流水线（dense=Embedding 向量、sparse=BM25 稀疏向量，R-36 混合检索）。
    与 ChunkVO 区分：本类是向量库写入载具，多出 dense/sparse 两个向量字段。
    """

    chunk_id: str                                   # 对齐 Milvus chunk_id / 缓存 key
    doc_id: str
    version: str
    domain: str
    chapter: str | None = None
    seq_no: int = 0
    content: str = ""                               # 切片原文（供稀疏向量与溯源）
    content_hash: str | None = None
    dense: list[float] = Field(default_factory=list)         # 稠密向量（Embedding）
    sparse: dict[str, float] = Field(default_factory=dict)   # 稀疏向量（BM25）


class PromptBundle(BaseModel):
    """[自定义] 09 §4.3 ILLMClient.complete 入参（一次模型调用的完整 Prompt）。

    依据：09 §7.5 Prompt 全文（P-01~P-05，变量用 {{...}}，模板含 tool_registry_json、
    context、question）+ X-06 模型标识与推理参数全配置化。
    红线 R-07：本对象严禁包含 Principal / DataScope / 任何 scope_* 权限字段。
    """

    system_prompt: str                       # 系统消息（P-01/P-02/P-04 等模板填充后）
    user_prompt: str                         # 用户消息（问题 + 检索上下文）
    model: str | None = None                 # 模型标识，配置化（X-06）
    temperature: float | None = None         # 推理参数，配置化（X-06）
    max_tokens: int | None = None            # 推理参数，配置化（X-06）
    template_id: str | None = None           # Prompt 模板编号（P-01..P-05，便于审计）


class LLMResult(BaseModel):
    """[自定义] 09 §4.3 ILLMClient.complete 返回（模型原始输出）。

    依据：08 行 1263/1273 SSE done 帧 usage {prompt_tokens, completion_tokens}；
    P-01 意图路由输出为 JSON 文本（含 perm_attempt 标记），由上层解析，不在此结构化。
    """

    content: str                             # 模型输出文本（意图路由为 JSON 字符串）
    model: str | None = None                 # 实际调用模型标识
    usage: dict[str, int] = Field(default_factory=dict)  # {prompt_tokens, completion_tokens}
    finish_reason: str | None = None         # stop/length/tool_calls
    response_ms: int | None = None           # 本次调用耗时
