"""编排状态 Schema（09 §8.1 ChatState TypedDict）。

红线：State 不得出现 Principal / DataScope / scope_* / role（R-07）。
权限判定在节点内经抽象接口完成，结果只以布尔/过滤后数据回写 State。
"""
from __future__ import annotations

from typing import Any, TypedDict

from app.contracts.dto import Citation, MessageVO, QueryResult


class ChatState(TypedDict, total=False):
    trace_id: str
    session_id: int
    user_content: str
    history: list[MessageVO]
    intent_type: str
    tool_name: str | None
    params: dict
    perm_attempt: bool
    need_clarify: bool
    clarify_question: str | None
    query_result: QueryResult | None
    citations: list[Citation]
    answer: str
    sources: list[Citation]
    error: Any
    response_ms: int | None


__all__ = ["ChatState"]
