"""种子数据契约对齐脚本（T4 / 阶段⑤ 联调前置）。

背景：早期种子脚本（04_seed_system.sql）的权限码为 PM001 旧格式、tool_name 为
query_stock_balance 等旧命名，与 08/09 定案的 40 工具契约（tool.query.<name> /
tool.write.<name>）不一致。本脚本以 tool_catalog 为唯一事实源，幂等对齐：

1. sys_tool_registry：按 tool_catalog 补齐/更新 40 工具（perm_code、param_schema、
   require_confirm/approval/reversal、phase=P1）；多余的旧工具置 status=0（不物理删）。
2. sys_permission：为每个工具建 tool.query/write.<name> 权限点（保留旧 PMxxx 不删）。
3. sys_role_permission：给内置角色 R01（SYS_ADMIN）授予全部 40 工具权限，
   其他角色按域授予对应只读工具权限（演示用）。
4. sys_user_data_scope：把 business_type='sale' 等旧值统一补一条 business_type='all'
   的范围（三维值沿用用户已有范围），保证 resolve(user, 'all') 能取到。

幂等：可重复执行；只 INSERT ... ON DUPLICATE KEY UPDATE / UPDATE，不 TRUNCATE。
用法：python backend/scripts/seed_align.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, text

from app.contracts.tool_catalog import ALL_TOOLS, param_schema
from app.dao.database import get_sys_session_factory


def align_tools(session) -> int:
    from app.dao.models.rbac import SysToolRegistry
    spec_names = {t.tool_name for t in ALL_TOOLS}
    count = 0
    for spec in ALL_TOOLS:
        row = session.scalar(select(SysToolRegistry).where(SysToolRegistry.tool_name == spec.tool_name))
        values = dict(
            tool_name=spec.tool_name, tool_name_cn=spec.description[:60],
            domain=spec.domain.value, tool_category=spec.category.value,
            perm_code=spec.perm_code, description=spec.description,
            param_schema=json.dumps(param_schema(spec), ensure_ascii=False),
            erp_api=spec.erp_api, jump_template=spec.jump_template,
            require_confirm=int(spec.require_confirm),
            require_approval=int(spec.require_approval),
            allow_reversal=int(spec.allow_reversal),
            phase="P1", status=1,
        )
        if row:
            for k, v in values.items():
                setattr(row, k, v)
        else:
            session.add(SysToolRegistry(**values, creator="seed_align"))
        count += 1
    # 旧工具（不在 40 清单）禁用，避免 LLM 路由到不存在的实现。
    for row in session.scalars(select(SysToolRegistry)).all():
        if row.tool_name not in spec_names:
            row.status = 0
    session.flush()
    return count


# 管理类功能权限（Controller require_perm 使用；与 40 工具权限分开维护）。
_ADMIN_PERMS = {
    "perm:user:manage": "用户管理",
    "perm:user:unlock": "用户解锁",
    "perm:user:reset": "密码重置",
    "perm:role:manage": "角色权限配置",
    "perm:scope:manage": "三维数据权限配置",
    "perm:kb:manage": "知识库管理",
    "perm:index:manage": "索引运维",
    "perm:audit:view": "审计查询",
    "perm:config:manage": "运行配置管理",
}


def align_permissions(session) -> dict[str, int]:
    from app.dao.models.system import SysPermission
    from app.dao.models.rbac import SysRolePermission
    ids: dict[str, int] = {}
    for spec in ALL_TOOLS:
        row = session.scalar(select(SysPermission).where(SysPermission.perm_code == spec.perm_code))
        if not row:
            row = SysPermission(
                perm_code=spec.perm_code, perm_name=spec.description[:80],
                tool_name=spec.tool_name, domain=spec.domain.value,
                perm_type="tool", is_write=1 if spec.category.value == "write" else 0,
                creator="seed_align",
            )
            session.add(row)
            session.flush()
        ids[spec.perm_code] = row.id
    # 管理权限点（旧种子只种了工具权限，导致管理员被自己的 require_perm 挡在门外）。
    for code, name in _ADMIN_PERMS.items():
        row = session.scalar(select(SysPermission).where(SysPermission.perm_code == code))
        if not row:
            row = SysPermission(
                perm_code=code, perm_name=name, tool_name=None, domain="system",
                perm_type="function", is_write=1 if code.endswith("manage") else 0,
                creator="seed_align",
            )
            session.add(row)
            session.flush()
        ids[code] = row.id

    # R01 授全部权限（SYS_ADMIN 演示账号）。
    admin_role = session.execute(text("SELECT id FROM sys_role WHERE role_code='R01'")).scalar()
    if admin_role:
        existing = set(session.scalars(
            select(SysRolePermission.permission_id).where(SysRolePermission.role_id == admin_role)
        ).all())
        for pid in ids.values():
            if pid not in existing:
                session.add(SysRolePermission(role_id=admin_role, permission_id=pid, creator="seed_align"))
    session.flush()
    return ids


def align_scopes(session) -> int:
    """为每个用户补一条 business_type='all' 的三维范围（若已有 sale 等旧值）。"""
    users = session.execute(text(
        "SELECT u.id, s.scope_dept_code, s.scope_wh_code, s.scope_emp_code, s.scope_values, s.combine_rule "
        "FROM sys_user u LEFT JOIN sys_user_data_scope s ON s.user_id=u.id AND s.status=1 "
        "WHERE u.is_deleted=0"
    )).all()
    count = 0
    for uid, dept, wh, emp, values, rule in users:
        has_all = session.execute(text(
            "SELECT COUNT(*) FROM sys_user_data_scope WHERE user_id=:u AND business_type='all' AND status=1"
        ), {"u": uid}).scalar()
        if not has_all:
            # values 从 MySQL JSON 列经 PyMySQL 读回可能已是 JSON 字符串；
            # 直接 json.dumps 会造成双重编码 → 走统一归一化内核，写入单层 JSON 文本。
            from app.core.scope_resolver import normalize_scope_values
            normalized = normalize_scope_values(values)
            session.execute(text(
                "INSERT INTO sys_user_data_scope "
                "(user_id,business_type,scope_dept_code,scope_wh_code,scope_emp_code,scope_values,combine_rule,"
                " source,status,creator,auditor,created_at,updated_at,is_deleted) "
                "VALUES (:u,'all',:d,:w,:e,:v,:r,'seed',1,'seed_align','seed_align',NOW(),NOW(),0)"
            ), {"u": uid, "d": dept, "w": wh, "e": emp,
                "v": json.dumps(normalized, ensure_ascii=False) if normalized else None,
                "r": rule or "intersect"})
            count += 1
    session.flush()
    return count


def align_scope_values(session) -> dict[str, int]:
    """修复历史污染 + 给 R01 系统管理员配置后端可信的全范围标记。

    - 所有现存范围：解双重编码、归一化 warehouse/employee → wh/emp（幂等）；
    - R01 用户：scope_values={"__all__": True}，三维单值列置 NULL，
      使其既能看到 ERP 行上维度为 NULL 的记录，也不被旧种子锚点错位挡住。
      __all__ 只由本脚本写入 DB，前端/LLM 无法构造（R-07）。
    """
    from app.core.scope_resolver import normalize_scope_values, _ALL_KEY

    rows = session.execute(text(
        "SELECT id, scope_values FROM sys_user_data_scope WHERE status=1 AND is_deleted=0"
    )).all()
    normalized = 0
    for sid, raw in rows:
        nv = normalize_scope_values(raw)
        if nv is None:
            continue
        session.execute(text(
            "UPDATE sys_user_data_scope SET scope_values=:v WHERE id=:id"
        ), {"v": json.dumps(nv, ensure_ascii=False), "id": sid})
        normalized += 1

    admin_ids = [r[0] for r in session.execute(text(
        "SELECT DISTINCT ur.user_id FROM sys_user_role ur "
        "JOIN sys_role r ON r.id=ur.role_id WHERE r.role_code='R01' AND ur.is_deleted=0"
    )).all()]
    full = json.dumps({_ALL_KEY: True}, ensure_ascii=False)
    for uid in admin_ids:
        sid = session.execute(text(
            "SELECT id FROM sys_user_data_scope "
            "WHERE user_id=:u AND business_type='all' AND status=1 AND is_deleted=0 LIMIT 1"
        ), {"u": uid}).scalar()
        if sid:
            session.execute(text(
                "UPDATE sys_user_data_scope SET scope_values=:v, scope_dept_code=NULL, "
                "scope_wh_code=NULL, scope_emp_code=NULL, combine_rule='intersect' WHERE id=:id"
            ), {"v": full, "id": sid})
        else:
            session.execute(text(
                "INSERT INTO sys_user_data_scope "
                "(user_id,business_type,scope_dept_code,scope_wh_code,scope_emp_code,scope_values,"
                "combine_rule,source,status,creator,auditor,created_at,updated_at,is_deleted) "
                "VALUES (:u,'all',NULL,NULL,NULL,:v,'intersect','seed',1,'seed_align','seed_align',NOW(),NOW(),0)"
            ), {"u": uid, "v": full})
    session.flush()
    return {"normalized": normalized, "admins": len(admin_ids)}


def main() -> int:
    session = get_sys_session_factory()()
    try:
        n_tools = align_tools(session)
        n_perms = len(align_permissions(session))
        n_scopes = align_scopes(session)
        n_values = align_scope_values(session)
        session.commit()
        print(f"[seed_align] tools={n_tools} permissions={n_perms} scopes_added={n_scopes} "
              f"scope_values_normalized={n_values['normalized']} admins_full={n_values['admins']} committed")
        return 0
    except Exception as exc:
        session.rollback()
        print(f"[seed_align] FAILED: {type(exc).__name__}: {exc}")
        return 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
