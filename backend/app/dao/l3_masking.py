"""L3 字段级脱敏器（T3 · 09 §6 / §6.2 U-09）。

依据：
- 09 §6 L3：DAO 结果集 → 脱敏后 QueryResult；脱敏器异常 → 不返回原始行（500 + 留痕）；
- 09 §6.2 U-09 已裁决：按角色分级脱敏 + 字段清单进配置，高权限角色可见全值并留痕；
- 05/06 DDL 明确标注的敏感字段：erp_employee.id_card（身份证，脱敏存储）、
  erp_salary_record 全薪资列（L3 重点对象）。

设计（Karpathy 简洁优先）：
- 规则（字段清单）由调用方传入 rules 参数 —— "进配置"由上层把配置读出来注入，
  本模块不擅自改 config.py/.env.example（配置变更属高风险闸门）；
- DEFAULT_RULES 是基于 DDL 标注的内建默认清单，调用方可整体替换或增量合并；
- 角色分级：Principal.role_codes 与规则的 full_access_roles 有交集 → 可见全值 + 触发 audit 留痕；
- fail-closed：脱敏过程任何异常一律抛 DataMaskError（→ 500），绝不返回原始行；
- 本模块是纯函数集，不 import services/controllers（09 §3.1 包边界）。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable

from app.contracts.dto import Principal
from app.contracts.errors import ErrorCode

# 脱敏方式：mask=保留头尾中间打星 / blank=置空 / hash=SHA256 截断（不可逆但可关联）
MaskMethod = str
METHOD_MASK = "mask"
METHOD_BLANK = "blank"
METHOD_HASH = "hash"
_VALID_METHODS = frozenset({METHOD_MASK, METHOD_BLANK, METHOD_HASH})

# 审计留痕回调：仅传字段元数据，禁止传全值（09 §6.2 高权限可见留痕但不落敏感值）
AuditSink = Callable[[str, dict[str, Any]], None]


@dataclass(frozen=True)
class MaskRule:
    """单字段脱敏规则。

    - column：列名（匹配 QueryResult.rows 的 dict 键）；
    - method：mask / blank / hash；
    - full_access_roles：可见全值的角色编码集合（空集 = 任何角色都脱敏，fail-closed）；
    - mask_head / mask_tail：mask 方式保留的头尾字符数。
    """

    column: str
    method: MaskMethod
    full_access_roles: frozenset[str] = field(default_factory=frozenset)
    mask_head: int = 3
    mask_tail: int = 4

    def __post_init__(self) -> None:
        if self.method not in _VALID_METHODS:
            raise ValueError(f"未知脱敏方式 {self.method!r}，仅允许 {sorted(_VALID_METHODS)}")
        if self.mask_head < 0 or self.mask_tail < 0:
            raise ValueError("mask_head / mask_tail 不得为负数")


# 基于 DDL 标注的内建默认规则（05/06 DDL 逐列核实，非凭空预设）
# - erp_employee.id_card：DDL 注释"身份证号（脱敏存储）" → mask 保留前3后4
# - erp_salary_record 薪资列：DDL 表注释"字段级脱敏 L3 重点对象" → blank 置空
# - 高权限角色 HR_SALARY_VIEWER / SYS_ADMIN 可见全值并留痕（U-09 高权限可见）
_SALARY_COLUMNS = (
    "base_salary", "performance_salary", "allowance", "overtime_fee",
    "social_personal", "fund_personal", "tax", "other_deduction",
    "total_salary", "real_salary",
)
_FULL = frozenset({"HR_SALARY_VIEWER", "SYS_ADMIN"})

DEFAULT_RULES: tuple[MaskRule, ...] = (
    MaskRule("id_card", METHOD_MASK, full_access_roles=_FULL, mask_head=3, mask_tail=4),
    *(MaskRule(col, METHOD_BLANK, full_access_roles=_FULL) for col in _SALARY_COLUMNS),
)


def _apply_mask(value: Any, rule: MaskRule) -> Any:
    """按规则对单值脱敏；None 保持 None（NULL 不构造假值）。"""
    if value is None:
        return None
    text = str(value)
    if rule.method == METHOD_BLANK:
        return None
    if rule.method == METHOD_HASH:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    # mask：短串全遮；长串保留头尾
    if len(text) <= rule.mask_head + rule.mask_tail:
        return "*" * len(text)
    return text[: rule.mask_head] + "*" * (len(text) - rule.mask_head - rule.mask_tail) + text[-rule.mask_tail :]


class DataMaskError(Exception):
    """L3 脱敏失败（→ 500）。禁止把原始行作为降级结果返回。"""

    def __init__(self, cause: Exception) -> None:
        super().__init__(f"L3 脱敏失败，拒绝返回原始数据: {type(cause).__name__}")
        self.code = ErrorCode.INTERNAL
        self.cause = cause


def make_masker(
    rules: tuple[MaskRule, ...] = DEFAULT_RULES,
    principal: Principal | None = None,
    audit_sink: AuditSink | None = None,
) -> Callable[[list[dict[str, Any]]], list[dict[str, Any]]]:
    """构造注入 BaseRepository 的 masker（签名匹配 BaseRepository.mask_rows）。

    - rules：字段清单（可由上层从配置注入）；
    - principal：用于角色分级判定；None = 无角色 = 一律脱敏（fail-closed）；
    - audit_sink：高权限可见全值时的留痕回调，仅收元数据不含值。
    """
    roles = frozenset(principal.role_codes) if principal else frozenset()
    rule_by_col = {r.column: r for r in rules}

    def masker(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # fail-closed：输入形态异常也拒绝，不返回原始行
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise DataMaskError(TypeError("rows 必须是 list[dict]"))
        try:
            out: list[dict[str, Any]] = []
            for row in rows:
                new_row = dict(row)  # 不修改调用方传入的原始对象
                for col, rule in rule_by_col.items():
                    if col not in new_row:
                        continue
                    if roles & rule.full_access_roles:
                        # 高权限可见全值 + 留痕（只记元数据，不记值）
                        if audit_sink is not None:
                            audit_sink("L3_FULL_ACCESS", {
                                "column": col, "method": rule.method,
                                "user_id": principal.user_id if principal else None,
                            })
                        continue
                    new_row[col] = _apply_mask(new_row[col], rule)
                out.append(new_row)
            return out
        except DataMaskError:
            raise
        except Exception as exc:  # 脱敏器内部任何异常 → fail-closed，绝不返回原始行
            raise DataMaskError(exc) from exc

    return masker


__all__ = [
    "MaskRule", "MaskMethod", "METHOD_MASK", "METHOD_BLANK", "METHOD_HASH",
    "DEFAULT_RULES", "DataMaskError", "AuditSink", "make_masker",
]
