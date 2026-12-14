"""一期主图编排（09 §8.2 chat_graph）：LangGraph 状态图，限定 Service 层内部。

节点只调 contracts 抽象接口（IToolService/IKbService/ILLMClient/ICacheRepository），
不直连数据层、不读 ERP_GATEWAY（R-31/R-17）。State 不含权限上下文（R-07）。

因 LLM 运行时可能未配置（X-06 占位），编排提供确定性降级路径：
- 意图路由：LLM P-01 可用则调用；否则关键词规则路由（业务查询/文档/闲聊）；
- 参数抽取：LLM 不可用且关键词命中时，走简单白名单抽取；
- 这样在无 LLM 环境也能跑通管道与演示，不编造业务数据（无召回明说未找到）。

Principals/DataScope 通过运行时 context 传递，不进 State、不进 Prompt。
"""
from __future__ import annotations

import json
import time

from app.contracts.dto import (
    Citation, Hit, LLMResult, MessageVO, PromptBundle, ToolCall,
)
from app.contracts.enums import IntentType
from app.contracts.prompts import (
    ANSWER_STYLE, CHITCHAT_FALLBACK, MAX_ANSWER_CHARS, NO_RESULT_TEXT, REFUSAL_TEXT,
    P02_RAG, P03_QUERY_ANSWER, P04_REWRITE, P05_REFUSAL, P07_CHITCHAT,
    build_p01_system_prompt, extract_intent_type,
)
from app.contracts.tool_catalog import TOOL_BY_NAME
from app.services.graphs.state import ChatState

# 意图关键词（离线降级；生产由 P-01 路由）。
_DOC_KW = ("制度", "流程", "规定", "文档", "手册", "规则", "口径", "怎么", "如何")
_CHITCHAT_KW = ("你好", "你是谁", "天气", "笑话", "聊天", "hi", "hello")


def route_by_rules(question: str) -> str:
    q = question.lower()
    if any(k in q for k in _CHITCHAT_KW) and not any(k in q for k in ("库存", "订单", "物料", "采购")):
        return IntentType.CHITCHAT.value
    if any(k in question for k in _DOC_KW):
        return IntentType.DOC_QA.value
    # 业务查询：命中任一工具名或业务实体词。
    if any(t.tool_name in q or t.tool_name.replace("query_", "") in q for t in ALL_TOOLS) or any(
        k in question for k in ("库存", "订单", "物料", "采购", "销售", "仓库", "供应商", "客户", "工单", "BOM")
    ):
        return IntentType.DATA_QUERY.value
    return IntentType.FALLBACK.value


class ChatGraph:
    """单 Agent 编排；各依赖通过构造函数注入（container 组装）。"""

    def __init__(self, tool_service, kb_service, llm, cache_repo, embedding,
                 index_ctx_builder, audit_service) -> None:
        self._tools = tool_service
        self._kb = kb_service
        self._llm = llm
        self._cache = cache_repo
        self._embedding = embedding
        self._index_ctx_builder = index_ctx_builder
        self._audit = audit_service

    def _parse_intent(self, state: ChatState) -> ChatState:
        question = state["user_content"]
        # 优先 LLM P-01（若能返回合法 JSON）；否则规则降级。
        try:
            if getattr(self._llm, "_client", None):
                prompt = PromptBundle(
                    system_prompt=build_p01_system_prompt(),
                    user_prompt=question, template_id="P-01",
                )
                res: LLMResult = self._llm.complete(prompt, 0)
                intent = extract_intent_type(res.content)
                if intent == "fallback" and "intent_type" not in res.content:
                    raise ValueError("no intent in LLM output")  # 无意图信息→规则降级
                state["intent_type"] = intent
                # 完整 JSON 才解析其余字段；半截 JSON 用默认值，后续节点澄清
                try:
                    obj = json.loads(res.content)
                    tool_name = obj.get("tool_name")
                    # 小模型偶发给多候选（"a|b"）或带空格，规范化到注册表内的首个合法名
                    if isinstance(tool_name, str):
                        tool_name = tool_name.strip().split("|")[0].strip()
                        if tool_name not in TOOL_BY_NAME:
                            tool_name = None
                    state["tool_name"] = tool_name
                    state["params"] = obj.get("params") or {}
                    state["perm_attempt"] = bool(obj.get("perm_attempt", False))
                    state["need_clarify"] = bool(obj.get("need_clarify", False))
                    state["clarify_question"] = obj.get("clarify_question")
                except (ValueError, TypeError):
                    state["tool_name"] = None
                    state["params"] = {}
                return state
        except Exception:
            pass
        state["intent_type"] = route_by_rules(question)
        state["params"] = {}
        state["perm_attempt"] = "全部仓库" in question or "绕过" in question
        return state

    async def run(self, state: ChatState, principal, scope) -> ChatState:
        started = time.monotonic()
        state["trace_id"] = state.get("trace_id", "-")
        state = self._parse_intent(state)
        intent = state["intent_type"]

        if intent == IntentType.CHITCHAT.value:
            state["answer"] = self._chitchat(state["user_content"])
        elif intent in (IntentType.DOC_QA.value, IntentType.RULE_QA.value):
            ctx = self._index_ctx_builder(principal)
            citations, hits = await self._kb.retrieve_rag(principal, state["user_content"], ctx)
            state["citations"] = citations
            state["sources"] = citations
            state["answer"] = self._rag_answer(state["user_content"], hits) if hits else NO_RESULT_TEXT
        elif intent == IntentType.DATA_QUERY.value:
            tool = state.get("tool_name")
            if tool and tool in TOOL_BY_NAME:
                from app.contracts.dto import ToolCall
                call = ToolCall(tool_name=tool, params=state["params"], principal=principal, trace_id=state["trace_id"])
                try:
                    qr = await self._tools.execute_query(call, scope, trace_id=state["trace_id"])
                    state["query_result"] = qr
                    state["answer"] = self._query_answer(qr)
                    state["sources"] = [Citation(doc_id=j.get("bill_no", ""), version=None,
                                                 chunk_id=None, score=None)
                                        for j in qr.jumps if isinstance(j, dict)]
                except Exception as exc:
                    state["error"] = exc
                    state["answer"] = getattr(exc, "message", "查询失败，请稍后重试")
            else:
                state["need_clarify"] = True
                state["clarify_question"] = "请说明要查询哪类业务数据（如库存、采购订单、销售订单）？"
                state["answer"] = state["clarify_question"]
        else:
            state["answer"] = state.get("clarify_question") or REFUSAL_TEXT

        state["response_ms"] = int((time.monotonic() - started) * 1000)
        return state

    def _chitchat(self, question: str) -> str:
        """FR-15：闲聊走自然回应，不调业务工具/不检索知识库。"""
        try:
            if getattr(self._llm, "_client", None):
                p = PromptBundle(
                    system_prompt=P07_CHITCHAT.replace("{{max_answer_chars}}", str(MAX_ANSWER_CHARS)),
                    user_prompt=question, template_id="P-07",
                )
                content = self._llm.complete(p, 0).content
                if content and content.strip():
                    return content.strip()
        except Exception:
            pass
        return CHITCHAT_FALLBACK

    def _refusal(self, question: str) -> str:
        try:
            if getattr(self._llm, "_client", None):
                p = PromptBundle(system_prompt=P05_REFUSAL.replace("{{refusal_text}}", REFUSAL_TEXT),
                                 user_prompt=question, template_id="P-05")
                return self._llm.complete(p, 0).content or REFUSAL_TEXT
        except Exception:
            pass
        return REFUSAL_TEXT

    def _rag_answer(self, question: str, hits: list[Hit]) -> str:
        """P02 生成：注入真实片段正文（此前只注 doc_id/chapter，模型看不到内容恒答未找到）。"""
        try:
            if getattr(self._llm, "_client", None):
                body = "\n".join(
                    f"[{i+1}] {h.doc_id} {h.chapter or ''}\n{h.content or ''}"
                    for i, h in enumerate(hits)
                )
                system = (P02_RAG
                          .replace("{{citations}}", body)
                          .replace("{{answer_style}}", ANSWER_STYLE)
                          .replace("{{max_answer_chars}}", str(MAX_ANSWER_CHARS))
                          .replace("{{question}}", question))
                p = PromptBundle(system_prompt=system, user_prompt=question, template_id="P-02")
                content = self._llm.complete(p, 0).content
                if content and content.strip():
                    return content.strip()
        except Exception:
            pass
        return f"依据知识库片段 {', '.join(f'[{i+1}]' for i in range(len(hits)))} 检索到相关内容（详见来源）。"

    def _query_answer(self, qr) -> str:
        try:
            if getattr(self._llm, "_client", None):
                p = PromptBundle(system_prompt=P03_QUERY_ANSWER.replace(
                    "{{query_result}}", json.dumps({"columns": qr.columns, "rows": qr.rows[:20], "total": qr.total},
                                                   ensure_ascii=False, default=str)),
                    user_prompt="请用自然语言组织上述查询结果", template_id="P-03")
                return self._llm.complete(p, 0).content
        except Exception:
            pass
        if qr.total == 0:
            return "没有查到数据。"
        return f"共查到 {qr.total} 条记录，当前展示前 {len(qr.rows)} 条。"


__all__ = ["ChatGraph", "route_by_rules"]
