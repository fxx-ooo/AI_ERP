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
    from app.core.container import PageSlice
    repo = make_kb_repo(sys)
    slice_ = repo.paginate()
    return ok({"items": [_doc_vo(r) for r in slice_.items], "total": slice_.total})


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
    kb = build_kb_service(sys)
    domain = payload.get("domain", "purchase")
    citations = await kb.retrieve(principal, payload.get("question", ""), _index_ctx(principal.user_id, domain))
    return ok([c.model_dump() for c in citations])


def _doc_vo(row) -> dict:
    from app.core.mappers import iso
    return {
        "doc_id": row.doc_id, "title": row.title, "domain": row.domain,
        "cur_version": row.cur_version, "chunk_count": row.chunk_count,
        "index_status": row.index_status, "status": row.status,
        "created_at": iso(row.created_at),
    }
