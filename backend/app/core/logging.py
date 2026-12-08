"""结构化日志与 trace_id 上下文（T5 框架第 4 份产出物）。

设计依据：09 §11.4（X-20 已裁决：UUIDv4 trace_id + JSON 结构化日志 + 请求体脱敏
限长 500 字，密码 / Token / scope_* 屏蔽）、08 §2.2 统一响应结构。

约束：
- trace_id 用 contextvars 承载，async 并发任务天然隔离；入口 set、出口 reset（务必配对）。
- 日志单行 JSON 输出，trace_id 贯穿 Controller → Service → DAO → Gateway → 审计。
- 请求体 / 消息里的敏感键一律屏蔽；超过 500 字截断，避免日志膨胀。
- 只用标准库（logging / json / uuid / re / contextvars / sys / datetime），零新增依赖。
- Principal / DataScope 红线（09 §4.1）：本模块不接收也不落库任何权限上下文对象。
"""

from __future__ import annotations

import contextvars
import json
import logging
import re
import sys
import uuid
from datetime import datetime, timezone
from typing import Any

MAX_BODY_LEN = 500
_REDACTED = "***REDACTED***"

# 敏感键：口令 / 各类令牌 / 数据权限锚点（含 scope_* 通配）。
_SENSITIVE_KEY = re.compile(
    r"(password|passwd|pwd|token|secret|api[_-]?key|authorization|"
    r"data_scope|all_warehouse|scope_[a-z0-9_]+)",
    re.IGNORECASE,
)
# 行内 `key=value` / `key: value` 形式（覆盖非 JSON 的请求摘要与日志文本）。
_SENSITIVE_PAIR = re.compile(
    r"\b(password|passwd|pwd|token|secret|api[_-]?key|authorization|"
    r"data_scope|all_warehouse|scope_[a-z0-9_]+)\b\s*[:=]\s*"
    r"(\"[^\"]*\"|'[^']*'|[^\s,;&}]+)",
    re.IGNORECASE,
)
_BEARER = re.compile(r"\bBearer\s+[A-Za-z0-9._-]+", re.IGNORECASE)

_trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "aierp_trace_id", default=None
)


def new_trace_id() -> str:
    """生成 UUIDv4 十六进制 trace_id（X-20 裁决）。"""
    return uuid.uuid4().hex


def set_trace_id(trace_id: str) -> contextvars.Token[str | None]:
    """设置当前上下文的 trace_id；返回 token 供 reset_trace_id 配对使用。"""
    return _trace_id_var.set(trace_id)


def reset_trace_id(token: contextvars.Token[str | None]) -> None:
    """恢复上下文；中间件 MUST 在 finally 中调用，防止连接池复用串号。"""
    _trace_id_var.reset(token)


def get_trace_id() -> str | None:
    return _trace_id_var.get()


def _scrub(obj: Any) -> Any:
    """递归屏蔽 dict/list 中的敏感键；其他类型原样返回。"""
    if isinstance(obj, dict):
        return {
            key: (_REDACTED if _SENSITIVE_KEY.search(str(key)) else _scrub(value))
            for key, value in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [_scrub(item) for item in obj]
    return obj


def redact(value: Any, max_len: int = MAX_BODY_LEN) -> str:
    """请求体脱敏并限长，返回可直接写日志的字符串。

    - dict / list：先按键递归屏蔽，再序列化为 JSON；
    - str：先尝试按行内 key=value 与 Bearer 规则屏蔽，不截断内部合法 JSON 结构；
    - 最终统一截断到 max_len（默认 500 字），附截断标记。
    """
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        text = json.dumps(_scrub(value), ensure_ascii=False, default=str)
    else:
        text = str(value)
        text = _SENSITIVE_PAIR.sub(lambda m: f"{m.group(1)}={_REDACTED}", text)
        text = _BEARER.sub(f"Bearer {_REDACTED}", text)
    if len(text) > max_len:
        return text[:max_len] + "...<truncated>"
    return text


class JsonFormatter(logging.Formatter):
    """单行 JSON 日志；消息本身也过一遍脱敏，避免调用方把令牌写进 message。"""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _SENSITIVE_PAIR.sub(
                lambda m: f"{m.group(1)}={_REDACTED}",
                _BEARER.sub(f"Bearer {_REDACTED}", record.getMessage()),
            ),
            "trace_id": get_trace_id() or "-",
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO", *, force: bool = False) -> None:
    """配置 root logger 为 JSON 输出；幂等，不重复挂 handler。

    force=True 才清空已有 handler（例如完全接管 uvicorn 日志时），默认不破坏宿主配置。
    """
    root = logging.getLogger()
    root.setLevel(level.upper())
    if force:
        root.handlers.clear()
    if not any(isinstance(handler.formatter, JsonFormatter) for handler in root.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        root.addHandler(handler)
