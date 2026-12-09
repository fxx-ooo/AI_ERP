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


@router.get("/meta/enums")
async def enums(principal: Principal = Depends(current_principal)):
    return ok({name: [e.value for e in enum] for name, enum in ALL_ENUMS.items()})


@router.get("/meta/menu")
async def menu(principal: Principal = Depends(current_principal)):
    # U-03：按 12 模块出权限点到页面/接口，不细化到按钮。
    modules = ["auth", "admin", "chat", "tools", "write", "kb", "index", "erp", "audit", "config", "meta"]
    user_perms = set(principal.perm_codes or [])
    items = []
    for m in modules:
        codes = [p for p in user_perms if p.startswith(f"perm:") and m in p]
        items.append({"module": m, "perms": codes, "visible": bool(codes) or m in ("auth", "chat", "meta")})
    return ok(items)


@router.get("/meta/health")
async def health():
    from app.contracts.enums import Domain
    return ok({"status": "ok", "service": "aierp-agent"})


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


@router.get("/admin/config/sensitive-words")
async def sensitive_words(principal: Principal = Depends(require_perm("perm:config:manage")),
                          sys=Depends(get_sys_session)):
    rows = await run_sync(make_config_repo(sys).list_sensitive_words)
    return ok([{"word": r.word, "category": r.category, "action": r.action} for r in rows])
