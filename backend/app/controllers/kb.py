"""M07 知识库与文档路由（08 M07）：上传/登记/编辑/版本/切片/检索测试。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.contracts.dto import DocumentVO, IndexContext, Principal
from app.core.async_bridge import run_sync
from app.core.container import (
    build_kb_service, build_index_service, build_audit_service, get_sys_session,
    make_kb_repo, _index_ctx,
)
from app.core.deps import require_perm
from app.controllers.common import ok

router = APIRouter(prefix="/api/v1/kb", tags=["M07-知识库"])


@router.get("/documents")
async def list_documents(principal: Principal = Depends(require_perm("perm:kb:manage")),
                         sys=Depends(get_sys_session)):
    repo = make_kb_repo(sys)
    slice_ = repo.paginate()
    return ok({"items": [_doc_vo(r) for r in slice_.items], "total": slice_.total,
               "page": slice_.page, "page_size": slice_.page_size, "has_more": slice_.has_more})


@router.post("/documents")
async def register_document(payload: dict, principal: Principal = Depends(require_perm("perm:kb:manage")),
                            sys=Depends(get_sys_session)):
    """登记文档元数据（不上传正文）；正文走 /documents/upload 或在线编辑。"""
    import uuid
    from app.contracts.errors import ValidationError, ErrorCode
    doc_id = payload.get("doc_id") or uuid.uuid4().hex
    repo = make_kb_repo(sys)
    if repo.get_by_doc_id(doc_id):
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"doc_id": "exists"})
    from app.core.container import build_kb_document
    row = build_kb_document(sys, doc_id, payload, principal)
    return ok(_doc_vo(row))


@router.post("/documents/upload")
async def upload(file: UploadFile = File(...), domain: str = Form("purchase"),
                 principal: Principal = Depends(require_perm("perm:kb:manage")),
                 sys=Depends(get_sys_session)):
    """上传→登记→切片→摄取（长任务同步简化版）。"""
    from app.core.container import make_kb_repo
    import uuid
    content = (await file.read()).decode("utf-8", "replace")
    doc_id = uuid.uuid4().hex
    doc = DocumentVO(
        doc_id=doc_id, title=payload_title(file.filename), domain=domain,
        doc_type=file.filename.rsplit(".", 1)[-1] if "." in file.filename else "txt",
        file_name=file.filename, cur_version="V1.0",
    )
    object.__setattr__(doc, "content", content)  # DTO 不含 content，运行时注入供摄取
    kb = build_kb_service(sys)
    task = await kb.ingest(principal, doc, _index_ctx(principal.user_id, domain))
    return ok(task.model_dump())


def payload_title(filename: str | None) -> str:
    return (filename or "未命名文档").rsplit(".", 1)[0]


@router.post("/search/test")
async def search_test(payload: dict, principal: Principal = Depends(require_perm("perm:kb:manage")),
                      sys=Depends(get_sys_session)):
    """检索预览：兼容前端 query 与文档 question 两种入参，返回带正文的结构化命中。

    出参 {hits,index_slot,elapsed_ms,cache_hit} 与 mock 契约对齐；
    检索内核与 RAG 主链路共用（KbService._search），口径不漂移。
    """
    from app.contracts.errors import ValidationError, ErrorCode
    question = str(payload.get("query") or payload.get("question") or "").strip()
    if not question:
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"query": "required"})
    domain = payload.get("domain", "purchase")
    top_k = int(payload.get("top_k", 5) or 5)
    kb = build_kb_service(sys)
    result = await kb.retrieve_hits(principal, question, _index_ctx(principal.user_id, domain), top_k)
    return ok(result)


@router.get("/documents/{doc_id}")
async def document_detail(doc_id: str, principal: Principal = Depends(require_perm("perm:kb:manage")),
                          sys=Depends(get_sys_session)):
    repo = make_kb_repo(sys)
    row = await run_sync(repo.get_by_doc_id, doc_id)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    vo = _doc_vo(row)
    from sqlalchemy import text
    ver = await run_sync(lambda: sys.execute(text(
        "SELECT content FROM sys_kb_document_version WHERE doc_id=:d AND status=1 "
        "ORDER BY id DESC LIMIT 1"
    ), {"d": doc_id}).scalar())
    vo["content"] = ver or ""
    return ok(vo)


@router.delete("/documents/{doc_id}")
async def remove_document(doc_id: str, principal: Principal = Depends(require_perm("perm:kb:manage")),
                          sys=Depends(get_sys_session)):
    repo = make_kb_repo(sys)
    row = await run_sync(repo.get_by_doc_id, doc_id)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    row.is_deleted = 1
    await run_sync(repo.update, row)
    await run_sync(repo.commit)
    return ok({"doc_id": doc_id, "deleted": True})


@router.post("/documents/{doc_id}/content")
async def save_content(doc_id: str, payload: dict,
                       principal: Principal = Depends(require_perm("perm:kb:manage")),
                       sys=Depends(get_sys_session)):
    """在线编辑：保存一个新版本。"""
    from sqlalchemy import text
    repo = make_kb_repo(sys)
    row = await run_sync(repo.get_by_doc_id, doc_id)
    if not row:
        from app.contracts.errors import NotFoundError, ErrorCode
        raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
    latest = await run_sync(lambda: sys.execute(text(
        "SELECT version FROM sys_kb_document_version WHERE doc_id=:d ORDER BY id DESC LIMIT 1"
    ), {"d": doc_id}).scalar())
    import re
    num = 1
    if latest:
        m = re.search(r"(\d+)", latest)
        num = int(m.group(1)) + 1 if m else 2
    version = f"v{num}"
    await run_sync(lambda: sys.execute(text(
        "INSERT INTO sys_kb_document_version (doc_id, version, content, change_summary, editor, "
        "is_current, index_rebuilt, status, remark, creator, auditor, created_at, updated_at) "
        "VALUES (:d,:v,:c,:s,:e,0,0,1,:r,:e,:e,NOW(),NOW())"
    ), {"d": doc_id, "v": version, "c": payload.get("content", ""),
        "s": payload.get("remark", ""), "e": principal.username, "r": payload.get("remark", "")}))
    await run_sync(repo.commit)
    return ok({"doc_id": doc_id, "version": version, "saved": True})


@router.get("/documents/{doc_id}/versions")
async def doc_versions(doc_id: str, principal: Principal = Depends(require_perm("perm:kb:manage")),
                       sys=Depends(get_sys_session)):
    from sqlalchemy import text
    rows = await run_sync(lambda: sys.execute(text(
        "SELECT version, created_at, change_summary, is_current FROM sys_kb_document_version "
        "WHERE doc_id=:d AND status=1 ORDER BY id"
    ), {"d": doc_id}).mappings().all())
    return ok([{"version": r["version"],
                "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
                "change_summary": r["change_summary"], "is_current": r["is_current"]} for r in rows])


@router.get("/documents/{doc_id}/versions/diff")
async def doc_version_diff(doc_id: str, from_version: str = "v1", to_version: str = "v2",
                           principal: Principal = Depends(require_perm("perm:kb:manage")),
                           sys=Depends(get_sys_session)):
    from sqlalchemy import text
    def _load(v):
        return sys.execute(text(
            "SELECT content FROM sys_kb_document_version WHERE doc_id=:d AND version=:v ORDER BY id DESC LIMIT 1"
        ), {"d": doc_id, "v": v}).scalar() or ""
    old, new = await run_sync(lambda: _load(from_version)), await run_sync(lambda: _load(to_version))
    diff = []
    ol, nl = old.splitlines(), new.splitlines()
    for i in range(max(len(ol), len(nl))):
        o = ol[i] if i < len(ol) else None
        n = nl[i] if i < len(nl) else None
        if o != n:
            if n is not None:
                diff.append({"type": "add", "line": i + 1, "text": n})
            if o is not None:
                diff.append({"type": "del", "line": i + 1, "text": o})
    # 契约对齐：前端与 mock 均读 `diff`，同时保留 `diffs` 兼容旧调用方。
    return ok({"from_version": from_version, "to_version": to_version,
               "diff": diff, "diffs": diff})


@router.get("/documents/{doc_id}/chunks")
async def doc_chunks(doc_id: str, page: int = 1, page_size: int = 20,
                     principal: Principal = Depends(require_perm("perm:kb:manage")),
                     sys=Depends(get_sys_session)):
    repo = make_kb_repo(sys)
    version = await run_sync(lambda: repo.latest_version(doc_id)) or ""
    rows = await run_sync(lambda: repo.list_chunks(doc_id, version))
    start = (page - 1) * page_size
    items = [{"chunk_id": r.chunk_id, "seq_no": r.seq_no, "content": r.content,
              "char_count": len(r.content or "")} for r in rows[start:start + page_size]]
    return ok({"items": items, "total": len(rows), "page": page, "page_size": page_size,
               "has_more": start + page_size < len(rows)})


@router.post("/ingest/tasks/init")
async def ingest_init(payload: dict, principal: Principal = Depends(require_perm("perm:kb:manage")),
                      sys=Depends(get_sys_session)):
    """创建摄取任务：读真实正文切片后落 Redis 快照（pending）。"""
    from app.contracts.errors import ValidationError, ErrorCode
    doc_id = str(payload.get("doc_id") or "").strip()
    if not doc_id:
        raise ValidationError(ErrorCode.PARAM_INVALID, details={"doc_id": "required"})
    kb = build_kb_service(sys)
    domain = payload.get("domain") or "purchase"
    task = await kb.ingest_init(principal, doc_id, int(payload.get("batch_size", 50) or 50),
                                _index_ctx(principal.user_id, domain))
    return ok(task.model_dump())


@router.post("/ingest/tasks/{task_id}/step")
async def ingest_step(task_id: str,
                      principal: Principal = Depends(require_perm("perm:kb:manage")),
                      sys=Depends(get_sys_session)):
    """执行一批：真实 Embedding + A 同步写 + B 异步补，游标推进。"""
    task = await build_kb_service(sys).ingest_step(task_id)
    return ok(task.model_dump())


@router.get("/ingest/tasks/{task_id}/poll")
async def ingest_poll(task_id: str, principal: Principal = Depends(require_perm("perm:kb:manage")),
                      sys=Depends(get_sys_session)):
    """轮询任务真实进度（状态存 Redis，跨请求可续跑）。"""
    task = await build_kb_service(sys).ingest_poll(task_id)
    return ok(task.model_dump())


@router.post("/ingest/tasks/{task_id}/cancel")
async def ingest_cancel(task_id: str, principal: Principal = Depends(require_perm("perm:kb:manage")),
                        sys=Depends(get_sys_session)):
    """取消任务：置 expired，未处理切片不再执行。"""
    task = await build_kb_service(sys).ingest_cancel(task_id)
    return ok(task.model_dump())


def _doc_vo(row) -> dict:
    from app.core.mappers import iso
    return {
        "doc_id": row.doc_id, "title": row.title, "domain": row.domain,
        "cur_version": row.cur_version, "chunk_count": row.chunk_count,
        "index_status": row.index_status, "status": row.status,
        "file_size": row.file_size, "created_at": iso(row.created_at),
    }
