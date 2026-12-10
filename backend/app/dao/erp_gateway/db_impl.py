"""DbErpGateway（默认实现，ERP_GATEWAY=db）· 09 §5.5 / C 方案。

直连本地 aierp_erp 的 53 张表，复用 query_engine（与 http 实现同源）。
async 签名与 protocols.IErpGateway 一致；同步 Session 经 core.async_bridge 下沉线程池。
无状态应用级单例；Session 由调用方 Service 的 UnitOfWork 注入到每次调用。
"""
from __future__ import annotations

from typing import Any

from app.contracts.dto import (
    BillVO, HealthVO, QueryResult, ReverseResult, WriteExecResult,
)
from app.contracts.errors import DataSourceError, ErrorCode, NotFoundError
from app.core.async_bridge import run_sync
from app.dao.erp_gateway import query_engine
from app.dao.repositories.model_map import model_for_tool, columns_of
from sqlalchemy import func, select
from sqlalchemy.orm import Session


class DbErpGateway:
    """IErpGateway 的 db 实现；session_factory 注入以支持请求级 Session。"""

    def __init__(self, session_factory=None) -> None:
        self._session_factory = session_factory

    def _sessions(self):
        if self._session_factory is None:
            from app.dao.database import get_erp_session_factory
            return get_erp_session_factory()()
        return self._session_factory()

    async def query(self, tool_name: str, params: dict, scope, trace_id: str) -> QueryResult:
        session = self._sessions()
        try:
            return await run_sync(query_engine.query, session, tool_name, params, scope, trace_id)
        finally:
            session.close()

    async def write(self, tool_name, payload, scope, idem_key, tx) -> WriteExecResult:
        """写操作落库；由 Service 传入已开启的 TxContext（ERP Session 通过 tx 携带）。

        这里用 tx.tx_id 关联外部 UoW 的 session：container 在写链路把 UoW 注入本网关实例。
        """
        session = getattr(tx, "_session", None) or self._sessions()
        try:
            result = await run_sync(self._write_sync, session, tool_name, payload, scope, tx)
            return result
        finally:
            if getattr(tx, "_session", None) is None:
                session.close()

    def _write_sync(self, session: Session, tool_name: str, payload: dict, scope, tx) -> WriteExecResult:
        from app.dao.erp_gateway.write_engine import execute_write
        return execute_write(session, tool_name, payload, scope, tx)

    async def reverse(self, bill_no: str, reversal_type: str, tx, *, tool_name: str | None = None) -> ReverseResult:
        session = getattr(tx, "_session", None) or self._sessions()
        try:
            from app.dao.erp_gateway.write_engine import execute_reversal
            return await run_sync(execute_reversal, session, bill_no, reversal_type, tx, tool_name=tool_name)
        finally:
            if getattr(tx, "_session", None) is None:
                session.close()

    async def get_bill(self, bill_type: str, bill_no: str, scope) -> BillVO:
        session = self._sessions()
        try:
            return await run_sync(self._get_bill_sync, session, bill_type, bill_no, scope)
        finally:
            session.close()

    def _get_bill_sync(self, session, bill_type, bill_no, scope):
        from app.contracts.tool_catalog import TOOL_BY_NAME
        # bill_type 映射到主表：优先按域名找只读工具的主表。
        model = None
        for spec in TOOL_BY_NAME.values():
            if spec.domain.value == bill_type and spec.erp_table:
                model = __import__("app.dao.repositories.model_map", fromlist=["model_for_table"]).model_for_table(spec.erp_table)
                break
        if model is None:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"bill_type": bill_type})
        row = session.scalar(select(model).where(
            model.is_deleted == 0,
            getattr(model, "bill_no", getattr(model, "order_no", model.id)) == bill_no
            if hasattr(model, "bill_no") or hasattr(model, "order_no") else model.id == 0,
        ))
        if not row:
            raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"bill_no": bill_no})
        return BillVO(
            bill_type=bill_type, bill_no=bill_no,
            main=query_engine._row_to_dict(row, model), details=[],
            data_time=__import__("datetime").datetime.now().isoformat(timespec="seconds"), jumps=[],
        )

    async def dict(self, dict_type: str, scope) -> list[dict]:
        session = self._sessions()
        try:
            from app.dao.erp_gateway.dict_data import DICT_BUILDERS
            builder = DICT_BUILDERS.get(dict_type)
            if not builder:
                return []
            return await run_sync(builder, session)
        finally:
            session.close()

    async def health(self) -> HealthVO:
        from sqlalchemy import text
        try:
            session = self._sessions()
            try:
                n = session.execute(text(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = DATABASE() AND table_name LIKE 'erp\\_%'"
                )).scalar() or 0
            finally:
                session.close()
            return HealthVO(status="ok", gateway_mode="db", tables=int(n), internal_only=True)
        except Exception:
            return HealthVO(status="degraded", gateway_mode="db", tables=0, internal_only=True)


__all__ = ["DbErpGateway"]
