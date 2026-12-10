"""写操作服务（T9 · 09 §10，IWriteService 实现）：10 状态机 + 幂等 + 事务 + 审计。

状态：preview→confirmed→pending_approval→approved→executing→executed（旁路 rejected/
expired/reversed/failed）。迁移走 WRITE_TRANSITIONS 乐观条件（from_status 不符即 5001）。
- 预览：只写 sys_write_request，绝不写 erp_*（不变量①）；
- 确认：now < confirm_expire_at（T-32 10min）；用户取消落 expired（U-11）；
- 审批：一期自批（T-29）；执行：幂等 acquire → ERP 事务 → 系统库状态 → 审计（X-09）；
- 撤销：allow_reversal 校验 + 快照回退（X-19）；LLM 无执行权（FR-17）。

只依赖 contracts + core；Gateway/仓储是抽象（不 import dao，dep_check 铁律）。
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from app.contracts.dto import (
    AuditEvent, Principal, ReversalVO, ToolCall, WriteRequestVO,
)
from app.contracts.enums import (
    WRITE_TRANSITIONS, PermLayer, ReversalType, WriteStatus,
)
from app.contracts.errors import (
    IdempotencyError, PermissionError, StateConflictError, ValidationError,
    ErrorCode, DataSourceError,
)
from app.contracts.protocols import IWriteService
from app.contracts.tool_catalog import TOOL_BY_NAME
from app.core.async_bridge import run_sync
from app.core.config import get_settings
from app.core.permission import has_function_permission, l1_validate
from app.core.tx import unit_of_work


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _payload_hash(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def _req_no() -> str:
    return "WR" + datetime.now().strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:6].upper()


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def _vo(row) -> WriteRequestVO:
    return WriteRequestVO(
        req_no=row.req_no, tool_name=row.tool_name, payload=row.payload or {},
        preview=row.preview, status=row.status, confirm_expire_at=_iso(row.confirm_expire_at),
        approved_at=_iso(row.approved_at), executed_at=_iso(row.executed_at),
        erp_bill_no=row.erp_bill_no, fail_reason=row.fail_reason, idem_key=row.idem_key,
    )


class WriteService(IWriteService):
    def __init__(self, write_repo, idem_repo, gateway, audit_service, scope_resolver=None) -> None:
        self._repo = write_repo
        self._idem = idem_repo
        self._gateway = gateway
        self._audit = audit_service
        self._scope = scope_resolver

    def _transition(self, req_no: str, from_status: str, to_status: str):
        if to_status not in WRITE_TRANSITIONS.get(from_status, frozenset()):
            raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT, details={
                "from": from_status, "to": to_status, "req_no": req_no})
        row = self._repo.get_by_req_no(req_no)
        if not row or row.status != from_status:
            raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT, details={
                "current": getattr(row, "status", None), "expected": from_status})
        row.status = to_status
        self._repo.update(row)
        self._repo.commit()  # Service 是事务边界：跨请求必须可见（BaseRepository 只 flush）
        return row

    async def preview(self, call: ToolCall, idem_key: str, *, principal: Principal = None,
                      trace_id: str | None = None) -> WriteRequestVO:
        spec = TOOL_BY_NAME.get(call.tool_name)
        if not spec or spec.category.value != "write":
            raise ValidationError(ErrorCode.TOOL_PARAM_INVALID, details={"tool_name": call.tool_name})
        p = principal or call.principal
        if not has_function_permission(p.perm_codes, spec.perm_code):
            raise PermissionError(ErrorCode.NO_FUNCTION_PERMISSION)
        l1 = l1_validate(spec, call.params)
        if l1.missing:
            raise ValidationError(ErrorCode.PARAM_INCOMPLETE, details={"missing": l1.missing})
        preview = {"tool_name": call.tool_name, "changes": _preview_changes(spec.tool_name, l1.clean_params)}
        expire = _now() + timedelta(seconds=get_settings().write_confirm_ttl)

        def _do():
            row = self._repo.create_request(
                req_no=_req_no(), user_id=p.user_id, tool_name=call.tool_name,
                domain=spec.domain.value, payload=l1.clean_params, preview=preview,
                preview_hash=_payload_hash(l1.clean_params), status=WriteStatus.PREVIEW.value,
                confirm_expire_at=expire, idem_key=idem_key or uuid.uuid4().hex,
                perm_snapshot={"role_codes": p.role_codes, "perm_codes": p.perm_codes},
                creator=p.username,
            )
            self._repo.commit()  # 预览落系统库；ERP 零写入（不变量①）
            return _vo(row)
        return await run_sync(_do)

    async def confirm(self, principal: Principal, req_no: str) -> WriteRequestVO:
        def _do():
            row = self._repo.get_by_req_no(req_no)
            if not row:
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT)
            if row.user_id != principal.user_id:
                raise PermissionError(ErrorCode.NO_FUNCTION_PERMISSION)
            if row.status == WriteStatus.PREVIEW.value:
                if row.confirm_expire_at and row.confirm_expire_at < _now():
                    self._transition(req_no, WriteStatus.PREVIEW.value, WriteStatus.EXPIRED.value)
                    raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT, details={"reason": "expired"})
                row.confirm_at = _now()
                self._transition(req_no, WriteStatus.PREVIEW.value, WriteStatus.CONFIRMED.value)
            return _vo(self._repo.get_by_req_no(req_no))
        return await run_sync(_do)

    async def cancel(self, principal: Principal, req_no: str) -> WriteRequestVO:
        def _do():
            row = self._repo.get_by_req_no(req_no)
            if not row or row.user_id != principal.user_id:
                raise PermissionError(ErrorCode.NO_FUNCTION_PERMISSION)
            if row.status not in (WriteStatus.PREVIEW.value, WriteStatus.CONFIRMED.value):
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT)
            self._transition(req_no, row.status, WriteStatus.EXPIRED.value)  # U-11 取消落 expired
            return _vo(self._repo.get_by_req_no(req_no))
        return await run_sync(_do)

    async def approve(self, principal: Principal, req_no: str, result: str = "approved") -> WriteRequestVO:
        def _do():
            row = self._repo.get_by_req_no(req_no)
            if not row:
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT)
            if result == "approved":
                self._transition(req_no, WriteStatus.CONFIRMED.value, WriteStatus.PENDING_APPROVAL.value)
                self._transition(req_no, WriteStatus.PENDING_APPROVAL.value, WriteStatus.APPROVED.value)
                row = self._repo.get_by_req_no(req_no)
                row.approved_at = _now()
                self._repo.update(row)
                self._repo.save_approval(
                    req_id=row.id, req_no=req_no, approver_id=principal.user_id,
                    approval_mode="self", result="approved", approved_at=_now(),
                )
                self._repo.commit()  # 审批记录 + approved_at 跨请求持久化
            else:
                self._transition(req_no, WriteStatus.CONFIRMED.value, WriteStatus.REJECTED.value)
            return _vo(self._repo.get_by_req_no(req_no))
        return await run_sync(_do)

    async def execute(self, principal: Principal, req_no: str, *, idem_key: str = "") -> WriteRequestVO:
        """执行：幂等 → ERP 事务 → 系统库状态 → 审计（两库顺序 X-09，无跨库单事务）。"""
        def _prep():
            row = self._repo.get_by_req_no(req_no)
            if not row:
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT)
            key = idem_key or row.idem_key
            # 幂等优先于状态检查：已 executed 的同 key 重放必须返回首次结果，而非 409。
            lease, hash_mismatch = self._idem.acquire(
                key, _payload_hash(row.payload or {}), row.user_id, row.tool_name,
                get_settings().idempotency_key_ttl,
            )
            if hash_mismatch:
                raise IdempotencyError(ErrorCode.IDEMPOTENCY_CONFLICT)
            if not lease.acquired:
                if lease.status == "done":
                    return None, _vo(self._repo.get_by_req_no(req_no)), None  # 重复提交返回首次结果
                raise IdempotencyError(ErrorCode.IDEMPOTENCY_CONFLICT)
            if row.status not in (WriteStatus.APPROVED.value, WriteStatus.EXECUTING.value):
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT, details={"current": row.status})
            if row.status == WriteStatus.APPROVED.value:
                self._transition(req_no, WriteStatus.APPROVED.value, WriteStatus.EXECUTING.value)
            else:
                self._repo.commit()  # 执行中重入：确保幂等租约已持久化
            # VO=None 表示"租约已获取，继续执行 ERP 写"；只有幂等命中才返回 VO 提前结束。
            return key, None, row

        key, vo, row = await run_sync(_prep)
        if vo is not None:
            return vo

        try:
            with unit_of_work(gateway_mode=get_settings().erp_gateway, idem_key=key, trace_id="-") as uow:
                tx = uow.dto()
                object.__setattr__(tx, "_session", uow.erp)
                # 后端实时 DataScope：由 scope_resolver 注入（不采信 perm_snapshot）。
                scope = await self._scope.resolve_async(row.user_id, row.domain) if self._scope else None
                exec_result = await self._gateway.write(row.tool_name, row.payload or {}, scope, key, tx)
                uow.commit_erp()  # ERP 数据先提交
        except Exception:
            def _fail():
                r = self._repo.get_by_req_no(req_no)
                if r and r.status == WriteStatus.EXECUTING.value:
                    self._transition(req_no, WriteStatus.EXECUTING.value, WriteStatus.FAILED.value)
                    r = self._repo.get_by_req_no(req_no)
                    r.fail_reason = "ERP execution failed"
                    self._repo.update(r)
                self._idem.release(key)
                self._repo.commit()  # 失败态 + 幂等释放必须跨请求可见，否则重试被误判
            await run_sync(_fail)
            raise

        def _done():
            self._transition(req_no, WriteStatus.EXECUTING.value, WriteStatus.EXECUTED.value)
            r = self._repo.get_by_req_no(req_no)
            r.erp_bill_no = exec_result.erp_bill_no
            r.exec_result = exec_result.model_dump()
            r.executed_at = _now()
            r.tx_id = tx.tx_id
            self._repo.update(r)
            self._idem.mark_done(key, req_no)
            self._repo.commit()  # executed 状态 + 幂等 done 标记持久化
            return _vo(r)
        return await run_sync(_done)

    async def reverse(self, principal: Principal, req_no: str, reason: str) -> ReversalVO:
        """撤销：ERP 冲销先落库 → 系统库状态转 reversed → 撤销单 + 审计（X-09 顺序）。

        失败时 ERP 整单回滚，write_request 保持 executed，撤销单记录失败原因，
        绝不出现"标了 reversed 但 ERP 单据还活着"的假象。
        """
        def _prep():
            row = self._repo.get_by_req_no(req_no)
            if not row:
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT)
            spec = TOOL_BY_NAME.get(row.tool_name)
            if not spec or not spec.allow_reversal:
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT, details={"reason": "not_reversible"})
            if row.status != WriteStatus.EXECUTED.value:
                raise StateConflictError(ErrorCode.WRITE_STATE_CONFLICT, details={"current": row.status})
            if not row.erp_bill_no:
                raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE,
                                      details={"reversal": "no_erp_bill_no", "req_no": req_no})
            return row, spec

        row, spec = await run_sync(_prep)

        # ERP 先冲销并提交（原单 + 明细整单标记，不物理删除）。
        with unit_of_work(gateway_mode=get_settings().erp_gateway, trace_id="-") as uow:
            tx = uow.dto()
            object.__setattr__(tx, "_session", uow.erp)
            try:
                erp_result = await self._gateway.reverse(
                    row.erp_bill_no, ReversalType.REVERSE.value, tx, tool_name=row.tool_name
                )
                uow.commit_erp()
            except Exception as exc:
                uow.rollback_all()
                def _record_failure():
                    self._repo.save_reversal(
                        req_id=row.id, req_no=req_no, reversal_type=ReversalType.REVERSE.value,
                        reason=reason, operator_id=principal.user_id,
                        original_snapshot={"payload": row.payload, "erp_bill_no": row.erp_bill_no},
                        reversal_status="failed", fail_reason=str(exc)[:500], reversed_at=_now(),
                    )
                    self._repo.commit()
                await run_sync(_record_failure)
                await self._audit.record(AuditEvent(
                    user_id=principal.user_id, username=principal.username,
                    event_type="WRITE_REVERSE",
                    action="reverse", tool_name=row.tool_name, target_type="write_request",
                    target_id=req_no, request_summary=f"撤销失败: {str(exc)[:120]}",
                    result="deny", perm_layer=PermLayer.L4.value, trace_id="-",
                ))
                raise

        def _done():
            self._transition(req_no, WriteStatus.EXECUTED.value, WriteStatus.REVERSED.value)
            rev = self._repo.save_reversal(
                req_id=row.id, req_no=req_no, reversal_type=ReversalType.REVERSE.value,
                reason=reason, operator_id=principal.user_id,
                original_snapshot={"payload": row.payload, "erp_bill_no": row.erp_bill_no},
                reverse_bill_no=erp_result.reverse_bill_no,
                reversal_status="success", reversed_at=_now(),
            )
            now = _now()
            row.reversed_at = now
            # 冲销单号/状态存 sys_write_reversal；request 表只承载状态机字段。
            self._repo.update(row)
            self._repo.commit()  # executed→reversed + 撤销单跨请求持久化
            return ReversalVO(
                req_no=req_no, reversal_status="reversed",
                reverse_bill_no=erp_result.reverse_bill_no, reversed_at=_iso(now),
            )
        vo = await run_sync(_done)
        await self._audit.record(AuditEvent(
            user_id=principal.user_id, username=principal.username,
            event_type="WRITE_REVERSE",
            action="reverse", tool_name=row.tool_name, target_type="write_request",
            target_id=req_no, request_summary=f"撤销成功 {row.erp_bill_no} → {vo.reverse_bill_no}",
            result="success", perm_layer=PermLayer.L4.value, trace_id="-",
        ))
        return vo

    def list_requests(self, filters: dict, page):
        slice_ = self._repo.paginate(filters=filters, query=page)
        return [_vo(r) for r in slice_.items], slice_.total

    def get_request(self, req_no: str):
        row = self._repo.get_by_req_no(req_no)
        return _vo(row) if row else None


def _preview_changes(tool_name: str, params: dict) -> list[str]:
    return [f"{k}={v}" for k, v in params.items() if k != "items"] + (
        [f"items={len(params['items'])}行"] if params.get("items") else []
    )


__all__ = ["WriteService"]
