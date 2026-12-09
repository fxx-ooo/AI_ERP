"""全局枚举字典（09 §2.6 / §10.1 / U-18 集中枚举裁决）。

所有跨层枚举只在此定义一次；contracts 层不 import 任何上层模块。
 StrEnum 让枚举值可直接作为 JSON 字符串，对齐 U-14「原生布尔 + 字符串枚举」。
"""
from __future__ import annotations

from enum import StrEnum


class IntentType(StrEnum):
    """P-01 意图路由五分类。"""

    DATA_QUERY = "data_query"
    DOC_QA = "doc_qa"
    RULE_QA = "rule_qa"
    CHITCHAT = "chitchat"
    FALLBACK = "fallback"


class Domain(StrEnum):
    """业务域（R-08 知识库域级隔离 + 工具分组）。"""

    PURCHASE = "purchase"
    INVENTORY = "inventory"
    PRODUCTION = "production"
    SALES = "sales"
    FINANCE = "finance"
    HR = "hr"
    QUALITY = "quality"
    SYSTEM = "system"


class ToolCategory(StrEnum):
    READ = "read"
    WRITE = "write"


class WriteStatus(StrEnum):
    """写操作 10 状态（09 §10.1；U-11 取消落 expired）。"""

    PREVIEW = "preview"
    CONFIRMED = "confirmed"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    EXECUTING = "executing"
    EXECUTED = "executed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    REVERSED = "reversed"
    FAILED = "failed"


# 合法状态迁移表（09 §10.2）：key=from，value=允许的 to 集合。
WRITE_TRANSITIONS: dict[str, frozenset[str]] = {
    WriteStatus.PREVIEW: frozenset({WriteStatus.CONFIRMED, WriteStatus.EXPIRED, WriteStatus.REJECTED}),
    WriteStatus.CONFIRMED: frozenset({WriteStatus.PENDING_APPROVAL, WriteStatus.EXPIRED, WriteStatus.REJECTED}),
    WriteStatus.PENDING_APPROVAL: frozenset({WriteStatus.APPROVED, WriteStatus.REJECTED}),
    WriteStatus.APPROVED: frozenset({WriteStatus.EXECUTING}),
    WriteStatus.EXECUTING: frozenset({WriteStatus.EXECUTED, WriteStatus.FAILED}),
    WriteStatus.EXECUTED: frozenset({WriteStatus.REVERSED}),
    WriteStatus.REJECTED: frozenset(),
    WriteStatus.EXPIRED: frozenset(),
    WriteStatus.REVERSED: frozenset(),
    WriteStatus.FAILED: frozenset(),
}

# 终态集合：进入后不可再迁移。
WRITE_TERMINAL = frozenset(
    {WriteStatus.REJECTED, WriteStatus.EXPIRED, WriteStatus.REVERSED, WriteStatus.FAILED}
)


class PermLayer(StrEnum):
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"
    L5 = "L5"


class ResultStatus(StrEnum):
    SUCCESS = "success"
    DENY = "deny"
    FAIL = "fail"


class IndexSlot(StrEnum):
    A = "A"
    B = "B"


class IndexStatus(StrEnum):
    PENDING = "pending"
    INDEXED = "indexed"
    FAILED = "failed"


class ReversalType(StrEnum):
    CANCEL = "cancel"
    REVERSE = "reverse"


class IdemStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    DONE = "done"
    RELEASED = "released"


class WatermarkStatus(StrEnum):
    SYNCED = "synced"
    SYNCING = "syncing"
    FAILED = "failed"


class ScopeCombineRule(StrEnum):
    INTERSECT = "intersect"  # T-23 三维取交集；同维度多值并集（X-15）。


ALL_ENUMS: dict[str, type[StrEnum]] = {
    "intent_type": IntentType,
    "domain": Domain,
    "tool_category": ToolCategory,
    "write_status": WriteStatus,
    "perm_layer": PermLayer,
    "result_status": ResultStatus,
    "index_slot": IndexSlot,
    "index_status": IndexStatus,
    "reversal_type": ReversalType,
    "idem_status": IdemStatus,
    "scope_combine_rule": ScopeCombineRule,
}

__all__ = list(ALL_ENUMS) + ["WRITE_TRANSITIONS", "WRITE_TERMINAL", "ALL_ENUMS"]
