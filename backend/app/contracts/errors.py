"""统一错误码表与异常类映射（T5 框架第 3 份产出物 · A = 错误码）。

设计依据：09 §11.1 完整错误码表（15 个分段错误码 + 成功码 0）、§11.2 异常类映射。
契约：
- AppError 是唯一向上抛出的业务异常基类；所有 catch 必须映射具体 AppError 或重抛，
  禁止万能 try-catch 吞异常（09 §11.2 / fxx 执行规范 §9）。
- 错误响应统一为 {code, message, data, trace_id}（08 §2.2），由全局异常中间件封装；
  本模块只提供码表、异常类与 to_response() 序列化，不写库、不读配置、不碰日志。
- 所有错误响应 MUST 写审计（L5）——由中间件在捕获处统一落 sys_audit_log，
  本模块不直接写审计，避免 DAO 反向依赖。
- message 不暴露堆栈 / SQL / 内部路径（09 §11.1 尾注）；InternalError 强制通用文案。
- 注意：PermissionError / ValidationError 与 Python 内建类同名，按 09 §11.2 原样保留。
  上层导入时建议使用别名（如 `from app.contracts.errors import PermissionError as BizPermissionError`），
  避免 `except PermissionError` 误捕内建类。

变更纪律：错误码编号、HTTP 状态、异常类归属严格对齐 09 §11.1/§11.2；
U-04 若调整编号规则，先改文档并经用户裁决，再同步本文件。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any


class ErrorCode(IntEnum):
    """09 §11.1 错误码常量。OK=0 是成功响应码，不可作为异常抛出。"""

    OK = 0
    NOT_AUTHENTICATED = 1001
    TOKEN_INVALID = 1002
    SESSION_TIMEOUT = 1003
    ACCOUNT_LOCKED = 1004
    NO_FUNCTION_PERMISSION = 2001
    CONTENT_REJECTED = 2002
    PARAM_INVALID = 3001
    RESOURCE_NOT_FOUND = 3002
    TOOL_PARAM_INVALID = 4001
    PARAM_INCOMPLETE = 4002
    ERP_SOURCE_UNAVAILABLE = 4003
    WRITE_STATE_CONFLICT = 5001
    IDEMPOTENCY_CONFLICT = 5002
    INDEX_GATE_BLOCKED = 6001
    INTERNAL = 7001


@dataclass(frozen=True, slots=True)
class ErrorMeta:
    """码表元数据：HTTP 状态 + 对外默认文案（不含任何内部细节）。"""

    http_status: int
    default_message: str


ERROR_CATALOG: dict[int, ErrorMeta] = {
    int(ErrorCode.OK): ErrorMeta(200, "成功"),
    int(ErrorCode.NOT_AUTHENTICATED): ErrorMeta(401, "未登录或 Token 缺失"),
    int(ErrorCode.TOKEN_INVALID): ErrorMeta(401, "Token 无效或已失效"),
    int(ErrorCode.SESSION_TIMEOUT): ErrorMeta(401, "会话已超时，请重新登录"),
    int(ErrorCode.ACCOUNT_LOCKED): ErrorMeta(423, "账号已被锁定，请稍后重试"),
    int(ErrorCode.NO_FUNCTION_PERMISSION): ErrorMeta(403, "无功能权限"),
    int(ErrorCode.CONTENT_REJECTED): ErrorMeta(403, "该问题不予回答"),
    int(ErrorCode.PARAM_INVALID): ErrorMeta(400, "参数校验失败"),
    int(ErrorCode.RESOURCE_NOT_FOUND): ErrorMeta(404, "资源不存在"),
    int(ErrorCode.TOOL_PARAM_INVALID): ErrorMeta(422, "工具参数不合法"),
    int(ErrorCode.PARAM_INCOMPLETE): ErrorMeta(422, "参数不全，需补充信息"),
    int(ErrorCode.ERP_SOURCE_UNAVAILABLE): ErrorMeta(
        503, "ERP 数据源不可用，请稍后重试"
    ),
    int(ErrorCode.WRITE_STATE_CONFLICT): ErrorMeta(409, "写请求状态冲突或已过期"),
    int(ErrorCode.IDEMPOTENCY_CONFLICT): ErrorMeta(409, "重复提交，幂等键冲突"),
    int(ErrorCode.INDEX_GATE_BLOCKED): ErrorMeta(503, "索引水位未追平，拒绝切换"),
    int(ErrorCode.INTERNAL): ErrorMeta(500, "系统内部错误"),
}


class AppError(Exception):
    """所有业务异常的共同基类。http_status 由码表唯一决定，调用方不可覆盖。"""

    # None = 根类，允许全部已注册错误码；子类用 frozenset 收窄合法码集合。
    _ALLOWED_CODES: frozenset[int] | None = None

    def __init__(
        self,
        code: ErrorCode | int,
        message: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        code_i = int(code)
        meta = ERROR_CATALOG.get(code_i)
        if meta is None:
            raise ValueError(f"未注册的错误码: {code_i}")
        if code_i == int(ErrorCode.OK):
            raise ValueError("成功码 0 不可作为异常抛出")
        allowed = type(self)._ALLOWED_CODES
        if allowed is not None and code_i not in allowed:
            raise ValueError(
                f"{type(self).__name__} 不接受错误码 {code_i}，仅允许 {sorted(allowed)}"
            )
        if details is not None and not isinstance(details, dict):
            raise ValueError(
                f"details 必须是 dict 或 None，实际类型={type(details).__name__}"
            )
        self.code = code_i
        self.http_status = meta.http_status
        self.message = message if message else meta.default_message
        self.details = details
        super().__init__(self.message)


class AuthError(AppError):
    """1001 / 1002 / 1003 / 1004：鉴权中间件与 IAuthService.login。"""

    _ALLOWED_CODES = frozenset(
        {
            int(ErrorCode.NOT_AUTHENTICATED),
            int(ErrorCode.TOKEN_INVALID),
            int(ErrorCode.SESSION_TIMEOUT),
            int(ErrorCode.ACCOUNT_LOCKED),
        }
    )


class PermissionError(AppError):
    """2001 / 2002：功能权限校验与 refusal_or_chat 节点。与内建同名，见模块头注释。"""

    _ALLOWED_CODES = frozenset(
        {int(ErrorCode.NO_FUNCTION_PERMISSION), int(ErrorCode.CONTENT_REJECTED)}
    )


class ValidationError(AppError):
    """3001 / 4001 / 4002：Controller / L1 / l1_validate / ask_user。与内建同名。"""

    _ALLOWED_CODES = frozenset(
        {
            int(ErrorCode.PARAM_INVALID),
            int(ErrorCode.TOOL_PARAM_INVALID),
            int(ErrorCode.PARAM_INCOMPLETE),
        }
    )


class NotFoundError(AppError):
    """3002：get_bill / Repository。越权按无数据处理，不提示「存在但无权」。"""

    _ALLOWED_CODES = frozenset({int(ErrorCode.RESOURCE_NOT_FOUND)})


class StateConflictError(AppError):
    """5001：写操作状态机（已过期 / 不可撤销）。"""

    _ALLOWED_CODES = frozenset({int(ErrorCode.WRITE_STATE_CONFLICT)})


class IdempotencyError(AppError):
    """5002：IIdempotencyRepository.acquire（同 key 不同 payload）。"""

    _ALLOWED_CODES = frozenset({int(ErrorCode.IDEMPOTENCY_CONFLICT)})


class DataSourceError(AppError):
    """4003：Gateway / Repository，fail-closed——绝不编造或返回旧数据冒充实时结果。"""

    _ALLOWED_CODES = frozenset({int(ErrorCode.ERP_SOURCE_UNAVAILABLE)})


class IndexGateError(AppError):
    """6001：IIndexService.switch 的 R-23 水位门禁。"""

    _ALLOWED_CODES = frozenset({int(ErrorCode.INDEX_GATE_BLOCKED)})


class InternalError(AppError):
    """7001：兜底。只接 details 供服务端日志/审计使用，不接 message，杜绝内部细节外泄。"""

    _ALLOWED_CODES = frozenset({int(ErrorCode.INTERNAL)})

    def __init__(self, details: dict[str, Any] | None = None) -> None:
        super().__init__(ErrorCode.INTERNAL, details=details)


def to_response(exc: AppError, trace_id: str) -> dict[str, Any]:
    """异常 → 统一响应体（08 §2.2）。全局异常中间件调用，审计由中间件另行落库。

    7001 的 data 恒为 None：details 只用于服务端日志，不进入前端响应。
    """
    return {
        "code": int(exc.code),
        "message": exc.message,
        "data": None if isinstance(exc, InternalError) else exc.details,
        "trace_id": trace_id,
    }
