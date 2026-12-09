"""权限共享内核（X-16：权限/审计抽为公共 Domain 组件，同级 Service 不互调）。

纯函数集，只依赖 contracts，不 import dao/services。职责：
- has_function_permission：功能权限（perm_codes 含 perm_code）；
- L1 参数白名单校验：丢弃越权字段（scope_*/data_scope/all_warehouse/...）并留痕，
  返回 (clean_params, dropped_keys)；参数不全返回缺失字段供 4002 追问；
- 敏感词/闲聊拦截判定辅助。

Service 层各模块调用本内核，彼此之间零 import（dep_check 同级不互调铁律）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.contracts.enums import PermLayer
from app.contracts.tool_catalog import FORBIDDEN_PARAMS, ToolSpec


@dataclass
class L1Result:
    clean_params: dict
    dropped: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    perm_attempt: bool = False


def has_function_permission(perm_codes: list[str], required: str | None) -> bool:
    if not required:
        return True
    return required in (perm_codes or [])


def l1_validate(spec: ToolSpec, params: dict) -> L1Result:
    """L1 白名单：① 丢弃越权字段并留痕；② 丢弃非白名单字段；③ 必填校验。

    越权字段命中 FORBIDDEN_PARAMS → perm_attempt=True（P-01 已标注则叠加），
    由调用方写审计 perm_layer=L1。参数值不在此做强类型转换（由具体工具执行层处理）。
    """
    dropped: list[str] = []
    perm_attempt = False
    clean: dict = {}
    for k, v in (params or {}).items():
        if k in FORBIDDEN_PARAMS:
            dropped.append(k)
            perm_attempt = True
            continue
        if k not in spec.allowed_params:
            dropped.append(k)
            continue
        if v is not None:
            clean[k] = v
    missing = [k for k in spec.required_params if k not in clean or clean[k] in ("", [], None)]
    return L1Result(clean_params=clean, dropped=dropped, missing=missing, perm_attempt=perm_attempt)


def contains_sensitive(content: str, words: list[str], *, match_type: str = "contains") -> bool:
    if not content:
        return False
    for w in words:
        if not w:
            continue
        if match_type == "exact" and content.strip() == w:
            return True
        if match_type == "contains" and w in content:
            return True
    return False


__all__ = ["L1Result", "has_function_permission", "l1_validate", "contains_sensitive"]
