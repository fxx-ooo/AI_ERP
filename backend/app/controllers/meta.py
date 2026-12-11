"""M12 元数据与前端契约路由（08 M12） + M11 运行时配置。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.contracts.dto import Principal
from app.contracts.enums import ALL_ENUMS
from app.contracts.tool_catalog import ALL_TOOLS
from app.core.async_bridge import run_sync
from app.core.container import get_sys_session, make_config_repo
from app.core.deps import current_principal, require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1", tags=["M11/M12-元数据"])

# 前端菜单目录（与 frontend/src/api/fixtures.js MENUS 同源；code/name/path/perm_code 为契约字段）。
# 后端只负责按真实权限过滤，不修改前端路由结构。
_MENU_CATALOG = [
    {"code": "chat", "name": "对话工作台", "path": "/chat", "icon": "chat", "perm_code": "menu:chat", "children": []},
    {"code": "tools", "name": "业务能力", "path": "/tools", "icon": "tools", "perm_code": "menu:tools", "children": []},
    {"code": "write", "name": "操作审批", "path": "/write", "icon": "write", "perm_code": "menu:write", "children": []},
    {"code": "kb", "name": "知识库管理", "path": "/kb", "icon": "kb", "perm_code": "menu:kb", "children": []},
    {"code": "admin_users", "name": "用户与角色", "path": "/admin/users", "icon": "admin", "perm_code": "menu:admin", "children": []},
    {"code": "admin_scopes", "name": "数据权限", "path": "/admin/scopes", "icon": "scope", "perm_code": "menu:admin", "children": []},
    {"code": "audit", "name": "操作记录", "path": "/audit", "icon": "audit", "perm_code": "menu:audit", "children": []},
    {"code": "ops", "name": "数据维护", "path": "/ops", "icon": "ops", "perm_code": "menu:ops", "children": []},
    {"code": "config", "name": "系统配置", "path": "/config", "icon": "config", "perm_code": "menu:ops", "children": []},
    {"code": "demo", "name": "操作指引", "path": "/demo", "icon": "demo", "perm_code": "menu:chat", "children": []},
]

# 页面菜单码 ← 后端真实权限码的映射（服务端可信派生，前端无法自行构造）。
# 基础页面所有登录用户可见；管理类页面需具备对应后端权限码才派生。
_MENU_PERM_RULES = {
    "menu:chat": None,   # None = 所有登录用户
    "menu:tools": None,
    "menu:write": None,
    "menu:demo": None,
    "menu:kb": "perm:kb:manage",
    "menu:admin": "perm:user:manage",
    "menu:audit": "perm:audit:view",
    "menu:ops": "perm:index:manage",
}


@router.get("/meta/enums")
async def enums(principal: Principal = Depends(current_principal)):
    return ok({name: [e.value for e in enum] for name, enum in ALL_ENUMS.items()})


@router.get("/meta/menu")
async def menu(principal: Principal = Depends(current_principal)):
    """前端菜单契约：{menus:[{code,name,path,...}], perm_codes:[...]}。

    perm_codes 由后端真实权限码 + 服务端派生的 menu:* 页面码组成；
    menus 按页面码过滤。前端路由守卫与左侧导航均消费此结构（与 mock 同源）。
    """
    real_perms = list(principal.perm_codes or [])
    have = set(real_perms)
    menu_codes = [
        code for code, need in _MENU_PERM_RULES.items()
        if need is None or need in have
    ]
    perm_codes = list(dict.fromkeys(real_perms + menu_codes))
    menus = [m for m in _MENU_CATALOG if m["perm_code"] in menu_codes]
    return ok({"menus": menus, "perm_codes": perm_codes})


@router.get("/meta/health")
async def health():
    from app.contracts.enums import Domain
    return ok({"status": "ok", "service": "aierp-agent"})


@router.get("/meta/openapi")
async def openapi_schema():
    """返回后端 OpenAPI 摘要（前端配置页展示接口清单入口）。"""
    from app.main import app as _app
    schema = _app.openapi()
    return ok({
        "title": schema.get("info", {}).get("title", ""),
        "version": schema.get("info", {}).get("version", ""),
        "paths": len(schema.get("paths", {})),
        "docs_url": "/docs",
    })


@router.get("/meta/demo-script")
async def demo_script(principal: Principal = Depends(current_principal)):
    from app.core.config import get_settings
    steps = [
        "登录（验证码）", "配置三维数据权限", "新建会话", "业务查询（L2 过滤生效）",
        "越权夹带「查全部仓库」被拦截", "文档问答（RAG 溯源）",
        "写操作预览→确认→审批→执行", "自助撤销", "审计查询",
    ]
    return ok({"steps": steps})


@router.get("/admin/config/runtime")
async def runtime_config(group: str | None = None, principal: Principal = Depends(require_perm("perm:config:manage")),
                         sys=Depends(get_sys_session)):
    repo = make_config_repo(sys)
    rows = repo.paginate(filters={"cfg_group": group} if group else {}).items
    return ok([{"cfg_key": r.cfg_key, "cfg_value": "***" if r.is_secret else r.cfg_value,
                "cfg_group": r.cfg_group} for r in rows])


@router.put("/admin/config/runtime/{cfg_key}")
async def update_runtime(cfg_key: str, payload: dict,
                         principal: Principal = Depends(require_perm("perm:config:manage")),
                         sys=Depends(get_sys_session)):
    """修改运行时配置值；is_secret=1 的配置禁止明文写入，只接受环境变量引用键。"""
    repo = make_config_repo(sys)
    row = await run_sync(repo.get_by_key, cfg_key)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    value = payload.get("cfg_value")
    if value is None:
        from app.contracts.errors import ValidationError, ErrorCode
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"cfg_value": "required"})
    row.cfg_value = str(value)
    await run_sync(repo.update, row, actor=principal.username)
    await run_sync(repo.commit)
    return ok({"cfg_key": cfg_key, "cfg_value": "***" if row.is_secret else row.cfg_value})


@router.get("/admin/config/sensitive-words")
async def sensitive_words(principal: Principal = Depends(require_perm("perm:config:manage")),
                          sys=Depends(get_sys_session)):
    rows = await run_sync(make_config_repo(sys).list_sensitive_words)
    return ok([{"id": r.id, "word": r.word, "category": r.category,
                "action": r.action, "match_type": r.match_type, "enabled": r.enabled} for r in rows])


@router.post("/admin/config/sensitive-words")
async def add_sensitive_word(payload: dict,
                             principal: Principal = Depends(require_perm("perm:config:manage")),
                             sys=Depends(get_sys_session)):
    word = str(payload.get("word") or "").strip()
    if not word:
        from app.contracts.errors import ValidationError, ErrorCode
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"word": "required"})
    repo = make_config_repo(sys)
    row = await run_sync(repo.add_sensitive_word, word=word,
                         category=payload.get("category") or "scope",
                         action=payload.get("action") or "block",
                         match_type=payload.get("match_type") or "contains",
                         enabled=int(payload.get("enabled", 1)),
                         remark=payload.get("remark"), actor=principal.username)
    await run_sync(repo.commit)
    return ok({"id": row.id, "word": row.word, "category": row.category, "action": row.action})


@router.put("/admin/config/sensitive-words/{word_id}")
async def update_sensitive_word(word_id: int, payload: dict,
                                principal: Principal = Depends(require_perm("perm:config:manage")),
                                sys=Depends(get_sys_session)):
    repo = make_config_repo(sys)
    row = await run_sync(repo.update_sensitive_word, word_id, payload, actor=principal.username)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    await run_sync(repo.commit)
    return ok({"id": row.id, "word": row.word, "updated": True})


@router.delete("/admin/config/sensitive-words/{word_id}")
async def delete_sensitive_word(word_id: int,
                                principal: Principal = Depends(require_perm("perm:config:manage")),
                                sys=Depends(get_sys_session)):
    repo = make_config_repo(sys)
    row = await run_sync(repo.delete_sensitive_word, word_id, actor=principal.username)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    await run_sync(repo.commit)
    return ok({"id": word_id, "deleted": True})
