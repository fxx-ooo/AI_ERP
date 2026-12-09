"""Controller 公共工具：统一响应封装 + trace_id 注入（08 §2.2）。"""
from __future__ import annotations

from app.core.logging import get_trace_id


def ok(data=None, *, trace_id: str | None = None) -> dict:
    return {
        "code": 0, "message": "成功", "data": data,
        "trace_id": trace_id or get_trace_id() or "-",
    }


__all__ = ["ok"]
