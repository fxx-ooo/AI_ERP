"""ErpGateway 工厂（09 §3.2 / C 方案）：唯一读 ERP_GATEWAY 配置的地方。

业务代码不得读 ERP_GATEWAY（R-17）；切换 db↔http 只改本工厂与 DI 绑定，
Controller/Service/View 零改动。
"""
from __future__ import annotations

from app.contracts.protocols import IErpGateway
from app.core.config import get_settings
from app.dao.erp_gateway.db_impl import DbErpGateway
from app.dao.erp_gateway.http_impl import HttpErpGateway


def make_erp_gateway() -> IErpGateway:
    mode = get_settings().erp_gateway
    if mode == "http":
        return HttpErpGateway()
    if mode == "db":
        return DbErpGateway()
    raise ValueError(f"未知 ERP_GATEWAY={mode!r}（只接受 db / http）")


__all__ = ["make_erp_gateway"]
