"""请求级事务上下文与 Session 作用域（09 §5.3 / §10.5，R-30 同步 Session）。

- 两库两 Session：sys（系统库状态）+ erp（业务数据），物理分离不做跨库单事务（A1）；
- Session 由本模块创建/关闭，Service 通过 TxContext 显式控制 commit/rollback；
- Repository 不自行 commit（BaseRepository 约定），事务边界只在 Service 层；
- 写操作顺序：ERP 数据先提交 → 系统库状态置 executed → 审计（两库最终一致，X-09）。
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterator

from sqlalchemy.orm import Session

from app.contracts.dto import TxContext as TxContextDTO
from app.dao.database import get_erp_session_factory, get_sys_session_factory


@dataclass
class UnitOfWork:
    """一个请求的系统库 + ERP 库双 Session 句柄。"""

    sys: Session
    erp: Session
    tx_id: str
    gateway_mode: str = "db"
    idem_key: str | None = None
    trace_id: str | None = None
    _committed: bool = field(default=False, init=False)

    def dto(self) -> TxContextDTO:
        return TxContextDTO(
            tx_id=self.tx_id,
            gateway_mode=self.gateway_mode,
            idem_key=self.idem_key,
            trace_id=self.trace_id,
            started_at=datetime.now(timezone.utc).isoformat(),
        )

    def commit_erp(self) -> None:
        self.erp.commit()

    def commit_sys(self) -> None:
        self.sys.commit()

    def rollback_all(self) -> None:
        self.erp.rollback()
        self.sys.rollback()

    def close(self) -> None:
        self.erp.close()
        self.sys.close()


@contextmanager
def unit_of_work(
    *, gateway_mode: str = "db", idem_key: str | None = None,
    trace_id: str | None = None,
) -> Iterator[UnitOfWork]:
    """工厂上下文：创建双 Session，退出时统一关闭（commit 由 Service 显式调用）。"""
    import uuid

    uow = UnitOfWork(
        sys=get_sys_session_factory()(),
        erp=get_erp_session_factory()(),
        tx_id=uuid.uuid4().hex,
        gateway_mode=gateway_mode,
        idem_key=idem_key,
        trace_id=trace_id,
    )
    try:
        yield uow
    except Exception:
        uow.rollback_all()
        raise
    finally:
        uow.close()


__all__ = ["UnitOfWork", "unit_of_work"]
