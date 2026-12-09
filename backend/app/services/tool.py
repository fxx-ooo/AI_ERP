"""工具服务（T8 · 08 M04/M05，IToolService 实现）。

- list_tools / get_schema：从注册表（tool_catalog 配置化）返回，功能权限过滤；
- execute_query：L1 白名单校验 → 后端读 DataScope → Gateway.query（L2/L3 在内）→ 审计；
- 不 import dao（Gateway 是抽象 IErpGateway），不 import 其他 Service（权限判定走 core.permission）。
"""
from __future__ import annotations

from app.contracts.dto import (
    DataScope, ParamSchema, Principal, QueryResult, ToolCall, ToolDescriptor,
)
from app.contracts.enums import Domain
from app.contracts.errors import PermissionError, ValidationError, ErrorCode
from app.contracts.protocols import IToolService
from app.contracts.tool_catalog import ALL_TOOLS, TOOL_BY_NAME, describe, param_schema
from app.core.permission import has_function_permission, l1_validate


class ToolService(IToolService):
    def __init__(self, gateway, audit_service, scope_resolver) -> None:
        self._gateway = gateway
        self._audit = audit_service
        self._scope_resolver = scope_resolver

    async def list_tools(self, principal: Principal, domain: str | None) -> list[ToolDescriptor]:
        out = []
        for spec in ALL_TOOLS:
            if domain and spec.domain.value != domain:
                continue
            if not has_function_permission(principal.perm_codes, spec.perm_code):
                continue
            out.append(ToolDescriptor(
                tool_name=spec.tool_name,
                domain=spec.domain.value,
                tool_category=spec.category.value,
                perm_code=spec.perm_code,
                description=spec.description,
                param_schema=param_schema(spec),
                require_confirm=spec.require_confirm,
                require_approval=spec.require_approval,
                allow_reversal=spec.allow_reversal,
                phase="P1", status=1,
            ))
        return out

    async def get_schema(self, principal: Principal, tool_name: str) -> ParamSchema:
        spec = TOOL_BY_NAME.get(tool_name)
        if not spec:
            raise ValidationError(ErrorCode.PARAM_INVALID, details={"tool_name": tool_name})
        return ParamSchema.model_validate(param_schema(spec))

    async def validate_params(self, tool_name: str, params: dict) -> dict:
        """M04-04 参数校验（不执行查询）。"""
        spec = TOOL_BY_NAME.get(tool_name)
        if not spec:
            raise ValidationError(ErrorCode.PARAM_INVALID, details={"tool_name": tool_name})
        result = l1_validate(spec, params)
        if result.missing:
            raise ValidationError(ErrorCode.PARAM_INCOMPLETE, details={"missing": result.missing})
        if result.dropped:
            raise ValidationError(ErrorCode.TOOL_PARAM_INVALID, details={"dropped": result.dropped})
        return result.clean_params

    async def execute_query(self, call: ToolCall, scope: DataScope, *, trace_id: str | None = None) -> QueryResult:
        spec = TOOL_BY_NAME.get(call.tool_name)
        if not spec:
            raise ValidationError(ErrorCode.PARAM_INVALID, details={"tool_name": call.tool_name})
        # L1 再次校验（不信任 LLM 输出）；越权字段丢弃并留痕。
        result = l1_validate(spec, call.params)
        if result.missing:
            raise ValidationError(ErrorCode.PARAM_INCOMPLETE, details={"missing": result.missing})
        if result.perm_attempt:
            await self._audit.record(_audit_event(call, "L1", "deny", result.dropped))
        # 后端读 DataScope（不采信前端/L1 传入的 scope 字段）；scope 由调用方注入。
        qr = await self._gateway.query(
            call.tool_name, result.clean_params, scope, trace_id or call.trace_id,
        )
        return qr


def _audit_event(call: ToolCall, layer: str, result: str, dropped: list[str]):
    from app.contracts.dto import AuditEvent
    return AuditEvent(
        user_id=call.principal.user_id, username=call.principal.username,
        session_id=None, event_type="tool_call", action="execute_query",
        tool_name=call.tool_name, result=result, perm_layer=layer,
        deny_reason=",".join(dropped) if dropped else None,
        request_summary="L1 dropped forbidden params", trace_id=call.trace_id,
    )


__all__ = ["ToolService"]
