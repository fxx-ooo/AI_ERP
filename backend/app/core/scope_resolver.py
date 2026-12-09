"""DataScope 解析器（X-16 共享内核：权限解析下沉，Service 零互调）。

供 ToolService / WriteService 共用：从 IDataScopeRepository 读取用户后端配置，
返回 DataScope（组织+仓库+业务员三维）。LLM/前端无权指定 scope（R-07）。
resolve_async 用 core.async_bridge 包同步仓储，供 async Service 调用。

本模块同时承载 scope_values 的健壮解析（纯函数，便于单测）：
- 兼容 MySQL JSON 列经 PyMySQL 读回后可能被双重编码的历史脏数据；
- 兼容一期种子脚本使用的 warehouse/employee 旧键名（X-15 约定为 wh/emp）；
- __all__ 标记表示后端可信的"系统管理员全范围"，一期演示约定，待正式拍板。
"""
from __future__ import annotations

import json
from typing import Any

from app.contracts.dto import DataScope
from app.core.async_bridge import run_sync

_ALL_KEY = "__all__"
_KEY_ALIASES = {"warehouse": "wh", "employee": "emp"}
_VALID_MULTI_KEYS = ("dept", "wh", "emp")


def is_full_access(scope: DataScope | None) -> bool:
    """是否后端标记的系统管理员全范围。前端/LLM 无法构造该标记。"""
    return bool(scope and scope.scope_values and scope.scope_values.get(_ALL_KEY) is True)


def normalize_scope_values(raw: Any) -> dict[str, Any] | None:
    """把 DB 里形态各异的 scope_values 归一为 l2_scope 可直接消费的 dict。

    处理链：
    1. 最多 3 层 json.loads（历史 seed_align 对 JSON 列二次 dumps 造成的双重编码）；
    2. 别名归一 warehouse→wh / employee→emp，并强制值为字符串列表；
    3. 保留 __all__ 全范围标记；其余未知键丢弃（fail-closed）。

    解析不出 dict 或结果为空 → None（单值锚点仍由 DataScope 单值字段生效）。
    """
    value = raw
    for _ in range(3):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (ValueError, TypeError):
                return None
        else:
            break
    if not isinstance(value, dict):
        return None

    out: dict[str, Any] = {}
    for key, val in value.items():
        key = _KEY_ALIASES.get(key, key)
        if key == _ALL_KEY:
            out[_ALL_KEY] = val is True
        elif key in _VALID_MULTI_KEYS and isinstance(val, (list, tuple, set)):
            items = [str(x) for x in val if x is not None]
            if items:
                out[key] = list(dict.fromkeys(items))  # 去重保序
    return out or None


def full_access_scope(business_type: str = "all") -> DataScope:
    """构造系统管理员全范围（仅 seed/后端内部使用，绝不采信外部输入）。"""
    return DataScope(
        business_type=business_type,
        scope_values={_ALL_KEY: True},
        combine_rule="intersect",
    )


class ScopeResolver:
    def __init__(self, scope_repo) -> None:
        self._repo = scope_repo

    def resolve(self, user_id: int, business_type: str = "all") -> DataScope | None:
        return self._repo.resolve(user_id, business_type)

    async def resolve_async(self, user_id: int, business_type: str = "all") -> DataScope | None:
        return await run_sync(self.resolve, user_id, business_type)


__all__ = [
    "ScopeResolver", "normalize_scope_values", "is_full_access",
    "full_access_scope", "_ALL_KEY",
]
