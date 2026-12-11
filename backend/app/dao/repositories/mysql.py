"""系统库 MySQL 仓储实现（T3/T6/T9：所有具体仓储继承 BaseRepository）。

- 只依赖 contracts + core + dao 内部模型，绝不 import services/controllers（09 §3.1）；
- 同步 Session（R-30），async 适配由 core/async_bridge 在上层完成；
- 每个仓储声明 SORTABLE_COLUMNS 白名单（U-05）；403 越权按无数据处理（3002）；
- 仓储不 commit（BaseRepository 约定），事务由 Service 的 UnitOfWork 管理。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, update

from app.contracts.dto import DataScope
from app.dao.models.audit import SysAuditLog
from app.dao.models.kb import SysKbChunk, SysKbDocument, SysKbDocumentVersion, SysKbIndexWatermark
from app.dao.models.misc import SysRuntimeConfig, SysSensitiveWord, SysUserFeedback
from app.dao.models.rbac import (
    SysPost, SysPostTool, SysRolePermission, SysToolRegistry,
    SysUserDataScope, SysUserRole,
)
from app.dao.models.system import SysLoginSession, SysPermission, SysRole, SysUser
from app.dao.models.write import (
    SysIdempotencyKey, SysWriteApproval, SysWriteRequest, SysWriteReversal,
)
from app.dao.repositories.base import BaseRepository


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UserRepository(BaseRepository[SysUser]):
    SORTABLE_COLUMNS = frozenset({"id", "username", "created_at", "status"})

    def __init__(self, session, **kw):
        super().__init__(session, SysUser, **kw)

    def get_by_username(self, username: str) -> SysUser | None:
        return self.session.scalar(
            select(SysUser).where(SysUser.username == username, SysUser.is_deleted == 0)
        )

    def roles_of(self, user_id: int) -> list[str]:
        rows = self.session.execute(
            select(SysRole.role_code)
            .join(SysUserRole, SysUserRole.role_id == SysRole.id)
            .where(SysUserRole.user_id == user_id, SysRole.is_deleted == 0, SysRole.status == 1)
        ).scalars().all()
        return list(rows)

    def perm_codes_of(self, user_id: int) -> list[str]:
        rows = self.session.execute(
            select(SysPermission.perm_code)
            .join(SysRolePermission, SysRolePermission.permission_id == SysPermission.id)
            .join(SysUserRole, SysUserRole.role_id == SysRolePermission.role_id)
            .where(
                SysUserRole.user_id == user_id,
                SysPermission.is_deleted == 0,
                SysPermission.status == 1 if hasattr(SysPermission, "status") else True,
            )
        ).scalars().all()
        return list(rows)

    def bump_token_version(self, user_id: int) -> None:
        user = self.session.get(SysUser, user_id)
        if user:
            user.token_version += 1

    def record_login(self, user_id: int, *, ip: str | None, ua: str | None) -> None:
        user = self.session.get(SysUser, user_id)
        if user:
            user.last_login_at = _now()
            user.last_login_ip = ip

    def reset_fail_count(self, user_id: int) -> None:
        user = self.session.get(SysUser, user_id)
        if user:
            user.fail_count = 0
            user.lock_until = None

    def incr_fail_count(self, user_id: int) -> tuple[int, datetime | None]:
        from app.core.security import lock_until
        user = self.session.get(SysUser, user_id)
        if not user:
            return 0, None
        user.fail_count = (user.fail_count or 0) + 1
        locked = lock_until(user.fail_count)
        if locked:
            user.lock_until = locked
            user.status = 2
        return user.fail_count, user.lock_until

    def assign_roles(self, user_id: int, role_ids: list[int]) -> list[str]:
        self.session.query(SysUserRole).filter(SysUserRole.user_id == user_id).delete(
            synchronize_session=False
        )
        for rid in role_ids:
            self.session.add(SysUserRole(user_id=user_id, role_id=rid))
        self.session.flush()
        return self.roles_of(user_id)

    def create_user(self, username: str, pwd_hash: str, payload: dict | None = None) -> SysUser:
        payload = payload or {}
        entity = SysUser(
            username=username, pwd_hash=pwd_hash,
            real_name=payload.get("real_name"), emp_code=payload.get("emp_code"),
            dept_code=payload.get("dept_code"), post_code=payload.get("post_code"),
            phone=payload.get("phone"), email=payload.get("email"),
            status=1, token_version=1, fail_count=0, must_change_pwd=0,
        )
        return self.insert(entity)


class RoleRepository(BaseRepository[SysRole]):
    SORTABLE_COLUMNS = frozenset({"id", "role_code", "created_at"})

    def __init__(self, session, **kw):
        super().__init__(session, SysRole, **kw)

    def get_by_code(self, role_code: str) -> SysRole | None:
        return self.session.scalar(
            select(SysRole).where(SysRole.role_code == role_code, SysRole.is_deleted == 0)
        )

    def perm_codes_of(self, role_id: int) -> list[str]:
        return list(self.session.execute(
            select(SysPermission.perm_code)
            .join(SysRolePermission, SysRolePermission.permission_id == SysPermission.id)
            .where(SysRolePermission.role_id == role_id, SysPermission.is_deleted == 0)
        ).scalars().all())

    def set_permissions(self, role_id: int, perm_ids: list[int]) -> None:
        self.session.query(SysRolePermission).filter(
            SysRolePermission.role_id == role_id
        ).delete(synchronize_session=False)
        for pid in perm_ids:
            self.session.add(SysRolePermission(role_id=role_id, permission_id=pid))

    def users_of(self, role_id: int) -> int:
        return self.session.scalar(
            select(SysUserRole.user_id).where(SysUserRole.role_id == role_id).count()
        ) or 0


class PermissionRepository(BaseRepository[SysPermission]):
    SORTABLE_COLUMNS = frozenset({"id", "perm_code", "domain"})

    def __init__(self, session, **kw):
        super().__init__(session, SysPermission, **kw)

    def list_by_codes(self, codes: list[str]) -> list[SysPermission]:
        if not codes:
            return []
        return list(self.session.scalars(
            select(SysPermission).where(
                SysPermission.perm_code.in_(codes), SysPermission.is_deleted == 0
            )
        ).all())


class DataScopeRepository(BaseRepository[SysUserDataScope]):
    SORTABLE_COLUMNS = frozenset({"id", "user_id", "business_type"})

    def __init__(self, session, **kw):
        super().__init__(session, SysUserDataScope, **kw)

    def resolve(self, user_id: int, business_type: str = "all") -> DataScope | None:
        row = self.session.scalar(
            select(SysUserDataScope).where(
                SysUserDataScope.user_id == user_id,
                SysUserDataScope.business_type == business_type,
                SysUserDataScope.status == 1,
                SysUserDataScope.is_deleted == 0,
            )
        )
        if not row:
            return None
        # 兼容历史种子造成的双重 JSON 编码 + warehouse/employee 旧键名；
        # 解析失败 fail-closed 为 None，单值锚点仍由下方字段生效。
        from app.core.scope_resolver import normalize_scope_values
        sv = normalize_scope_values(row.scope_values)
        return DataScope(
            business_type=row.business_type,
            scope_dept_code=row.scope_dept_code,
            scope_wh_code=row.scope_wh_code,
            scope_emp_code=row.scope_emp_code,
            scope_values=sv,
            combine_rule=row.combine_rule or "intersect",
        )

    def save_scope(self, user_id: int, business_type: str, scope: DataScope) -> SysUserDataScope:
        row = self.session.scalar(
            select(SysUserDataScope).where(
                SysUserDataScope.user_id == user_id,
                SysUserDataScope.business_type == business_type,
                SysUserDataScope.scope_dept_code.is_(scope.scope_dept_code),
                SysUserDataScope.scope_wh_code.is_(scope.scope_wh_code),
                SysUserDataScope.scope_emp_code.is_(scope.scope_emp_code),
            )
        )
        if row:
            row.scope_values = scope.scope_values
            row.combine_rule = scope.combine_rule
            row.source = "admin"
            return self.update(row)
        entity = SysUserDataScope(
            user_id=user_id, business_type=business_type,
            scope_dept_code=scope.scope_dept_code,
            scope_wh_code=scope.scope_wh_code,
            scope_emp_code=scope.scope_emp_code,
            scope_values=scope.scope_values, combine_rule=scope.combine_rule,
            source="admin", status=1,
        )
        return self.insert(entity)


class SessionRepository(BaseRepository[SysLoginSession]):
    SORTABLE_COLUMNS = frozenset({"id", "user_id", "login_at"})

    def __init__(self, session, **kw):
        super().__init__(session, SysLoginSession, **kw)

    def create(self, user_id, jti, token_version, expire_at, *, ip=None, ua=None):
        entity = SysLoginSession(
            user_id=user_id, jti=jti, token_version=token_version,
            login_at=_now(), expire_at=expire_at, login_ip=ip, user_agent=ua, status=1,
        )
        return self.insert(entity)

    def get_by_jti(self, jti: str):
        return self.session.scalar(select(SysLoginSession).where(SysLoginSession.jti == jti))

    def terminate(self, jti: str, reason: str) -> None:
        row = self.get_by_jti(jti)
        if row:
            row.status = 0
            row.logout_at = _now()
            row.end_reason = reason

    def terminate_all(self, user_id: int, reason: str) -> None:
        rows = self.session.scalars(
            select(SysLoginSession).where(
                SysLoginSession.user_id == user_id, SysLoginSession.status == 1
            )
        ).all()
        for row in rows:
            row.status = 0
            row.end_reason = reason
            row.logout_at = _now()

    def list_active(self, user_id: int):
        return list(self.session.scalars(
            select(SysLoginSession).where(
                SysLoginSession.user_id == user_id, SysLoginSession.status == 1
            )
        ).all())


class ToolRepository(BaseRepository[SysToolRegistry]):
    SORTABLE_COLUMNS = frozenset({"id", "tool_name", "domain"})

    def __init__(self, session, **kw):
        super().__init__(session, SysToolRegistry, **kw)

    def get_by_name(self, tool_name: str):
        return self.session.scalar(
            select(SysToolRegistry).where(
                SysToolRegistry.tool_name == tool_name, SysToolRegistry.is_deleted == 0
            )
        )

    def list_enabled(self, domain: str | None = None):
        stmt = select(SysToolRegistry).where(
            SysToolRegistry.status == 1, SysToolRegistry.is_deleted == 0
        )
        if domain:
            stmt = stmt.where(SysToolRegistry.domain == domain)
        return list(self.session.scalars(stmt).all())


class AuditRepository(BaseRepository[SysAuditLog]):
    SORTABLE_COLUMNS = frozenset({"id", "event_time", "event_type", "result"})

    def __init__(self, session, **kw):
        super().__init__(session, SysAuditLog, **kw)

    def append(self, event: Any) -> SysAuditLog:
        """event 为 AuditEvent DTO；request_summary 已由上层截断 200 字（X-18）。"""
        row = SysAuditLog(**{
            k: v for k, v in event.model_dump().items()
            if k in SysAuditLog.__table__.columns.keys() and k != "id"
        })
        return self.insert(row)

    EXPORT_COLUMNS = (
        "id", "event_time", "username", "event_type", "action", "tool_name",
        "target_type", "target_id", "result", "perm_layer", "deny_reason",
        "response_ms", "trace_id", "request_summary",
    )

    def export_rows(self, filters: dict, limit: int = 10000) -> list[dict]:
        """按过滤条件导出审计行（最多 limit 条），字段白名单固定，绑定参数。"""
        allowed = set(self.EXPORT_COLUMNS)
        stmt = self.base_stmt()
        for key, value in (filters or {}).items():
            if key in allowed and value not in (None, ""):
                stmt = stmt.where(getattr(SysAuditLog, key) == value)
        stmt = stmt.order_by(SysAuditLog.id.desc()).limit(limit)
        rows = self.session.scalars(stmt).all()
        out = []
        for r in rows:
            item = {}
            for c in self.EXPORT_COLUMNS:
                v = getattr(r, c, None)
                item[c] = v.isoformat(sep=" ") if hasattr(v, "isoformat") else v
            out.append(item)
        return out


class KbRepository(BaseRepository[SysKbDocument]):
    SORTABLE_COLUMNS = frozenset({"id", "doc_id", "domain", "created_at"})

    def __init__(self, session, **kw):
        super().__init__(session, SysKbDocument, **kw)

    def get_by_doc_id(self, doc_id: str):
        return self.session.scalar(
            select(SysKbDocument).where(
                SysKbDocument.doc_id == doc_id, SysKbDocument.is_deleted == 0
            )
        )

    def list_chunks(self, doc_id: str, version: str):
        return list(self.session.scalars(
            select(SysKbChunk).where(
                SysKbChunk.doc_id == doc_id, SysKbChunk.version == version,
                SysKbChunk.is_deleted == 0,
            )
        ).all())

    def list_chunks_by_domain(self, domain: str):
        """按业务域取全部有效切片（M08 索引重建按域重算向量用）。"""
        return list(self.session.scalars(
            select(SysKbChunk).where(
                SysKbChunk.domain == domain, SysKbChunk.is_deleted == 0,
            ).order_by(SysKbChunk.doc_id, SysKbChunk.seq_no)
        ).all())

    def save_chunks(self, chunks: list[SysKbChunk]) -> None:
        for c in chunks:
            self.session.add(c)
        self.session.flush()

    def save_chunk_vectors(self, vectors: list) -> None:
        """vectors: list[ChunkVector DTO] → sys_kb_chunk 行（A 已索引、B 待补写）。"""
        rows = []
        for v in vectors:
            d = v.model_dump() if hasattr(v, "model_dump") else v
            rows.append(SysKbChunk(
                chunk_id=d["chunk_id"], doc_id=d["doc_id"], version=d["version"],
                domain=d["domain"], chapter=d.get("chapter"), seq_no=d["seq_no"],
                content=d.get("content"), content_hash=d.get("content_hash") or "",
                index_a_status="indexed", index_b_status="pending",
            ))
        self.save_chunks(rows)

    def mark_b_indexed(self, chunk_ids: list[str]) -> None:
        self.session.query(SysKbChunk).filter(SysKbChunk.chunk_id.in_(chunk_ids)).update(
            {SysKbChunk.index_b_status: "indexed"}, synchronize_session=False
        )
        self.session.flush()

    def latest_version(self, doc_id: str) -> str | None:
        return self.session.scalar(
            select(SysKbDocumentVersion.version)
            .where(SysKbDocumentVersion.doc_id == doc_id)
            .order_by(SysKbDocumentVersion.created_at.desc())
            .limit(1)
        )

    def version_content(self, doc_id: str, version: str) -> str | None:
        """读取指定版本正文（任务机切片用的真实语料，非编造）。"""
        return self.session.scalar(
            select(SysKbDocumentVersion.content).where(
                SysKbDocumentVersion.doc_id == doc_id,
                SysKbDocumentVersion.version == version,
                SysKbDocumentVersion.status == 1,
            ).order_by(SysKbDocumentVersion.id.desc()).limit(1)
        )


class WatermarkRepository(BaseRepository[SysKbIndexWatermark]):
    SORTABLE_COLUMNS = frozenset({"id", "domain", "index_slot"})

    def __init__(self, session, **kw):
        super().__init__(session, SysKbIndexWatermark, **kw)

    def get(self, domain: str, slot: str):
        return self.session.scalar(
            select(SysKbIndexWatermark).where(
                SysKbIndexWatermark.domain == domain, SysKbIndexWatermark.index_slot == slot
            )
        )

    def upsert(self, domain: str, slot: str, **fields):
        row = self.get(domain, slot)
        if row:
            for k, v in fields.items():
                setattr(row, k, v)
            return self.update(row)
        entity = SysKbIndexWatermark(domain=domain, index_slot=slot, **fields)
        return self.insert(entity)

    def list_all(self):
        return list(self.session.scalars(select(SysKbIndexWatermark)).all())


class ConfigRepository(BaseRepository[SysRuntimeConfig]):
    SORTABLE_COLUMNS = frozenset({"id", "cfg_key", "cfg_group"})

    def __init__(self, session, **kw):
        super().__init__(session, SysRuntimeConfig, **kw)

    def get_by_key(self, cfg_key: str):
        return self.session.scalar(
            select(SysRuntimeConfig).where(SysRuntimeConfig.cfg_key == cfg_key)
        )

    def list_sensitive_words(self, enabled_only: bool = True):
        stmt = select(SysSensitiveWord)
        if enabled_only:
            stmt = stmt.where(SysSensitiveWord.enabled == 1)
        return list(self.session.scalars(stmt).all())

    # --- 敏感词 CRUD（M11 配置管理：前端按 id 删/改，业务唯一键 word）---
    def get_sensitive_word(self, word_id: int):
        return self.session.scalar(
            select(SysSensitiveWord).where(
                SysSensitiveWord.id == word_id, SysSensitiveWord.is_deleted == 0
            )
        )

    def add_sensitive_word(self, *, word: str, category: str = "scope",
                           action: str = "block", match_type: str = "contains",
                           enabled: int = 1, remark: str | None = None, actor=None):
        entity = SysSensitiveWord(word=word, category=category, action=action,
                                  match_type=match_type, enabled=enabled, remark=remark)
        return self.insert(entity, actor=actor)

    def update_sensitive_word(self, word_id: int, fields: dict, actor=None):
        row = self.get_sensitive_word(word_id)
        if not row:
            return None
        for k in ("word", "category", "action", "match_type", "enabled", "remark"):
            if k in fields and fields[k] is not None:
                setattr(row, k, fields[k])
        return self.update(row, actor=actor)

    def delete_sensitive_word(self, word_id: int, actor=None):
        row = self.get_sensitive_word(word_id)
        if not row:
            return None
        return self.soft_delete(row, actor=actor)


class FeedbackRepository(BaseRepository[SysUserFeedback]):
    SORTABLE_COLUMNS = frozenset({"id", "message_id", "created_at"})

    def __init__(self, session, **kw):
        super().__init__(session, SysUserFeedback, **kw)

    def save(self, message_id: str, user_id: int, **fields):
        row = self.session.scalar(
            select(SysUserFeedback).where(
                SysUserFeedback.message_id == message_id, SysUserFeedback.user_id == user_id
            )
        )
        if row:
            for k, v in fields.items():
                setattr(row, k, v)
            return self.update(row)
        return self.insert(SysUserFeedback(message_id=message_id, user_id=user_id, **fields))


class WriteRequestRepository(BaseRepository[SysWriteRequest]):
    SORTABLE_COLUMNS = frozenset({"id", "req_no", "status", "created_at"})

    def __init__(self, session, **kw):
        super().__init__(session, SysWriteRequest, **kw)

    def get_by_req_no(self, req_no: str):
        return self.session.scalar(
            select(SysWriteRequest).where(SysWriteRequest.req_no == req_no)
        )

    def create_request(self, **fields) -> SysWriteRequest:
        return self.insert(SysWriteRequest(**fields))

    def save_approval(self, **fields):
        self.session.add(SysWriteApproval(**fields))
        self.session.flush()

    def save_reversal(self, **fields):
        row = SysWriteReversal(**fields)
        self.session.add(row)
        self.session.flush()
        return row


class IdempotencyRepository(BaseRepository[SysIdempotencyKey]):
    SORTABLE_COLUMNS = frozenset({"id", "idem_key", "status"})

    def __init__(self, session, **kw):
        super().__init__(session, SysIdempotencyKey, **kw)

    def get_by_key(self, idem_key: str):
        return self.session.scalar(
            select(SysIdempotencyKey).where(SysIdempotencyKey.idem_key == idem_key)
        )

    def acquire(self, idem_key: str, payload_hash: str, user_id: int, tool_name: str, ttl_sec: int):
        """幂等租约：同 key 同 hash 返回已存在（acquired=False, status=done）；
        同 key 不同 hash → 冲突（由上层映射 5002）；无 key → 创建（acquired=True）。"""
        from app.contracts.dto import IdemLease
        row = self.get_by_key(idem_key)
        if row:
            return IdemLease(
                idem_key=idem_key, acquired=False,
                status="done" if row.status == "done" else "in_progress",
                payload_hash=row.payload_hash, result_ref=row.result_ref,
                expire_at=row.expire_at.isoformat() if row.expire_at else None,
            ), (row.payload_hash != payload_hash)
        entity = SysIdempotencyKey(
            idem_key=idem_key, req_id=None, user_id=user_id, tool_name=tool_name,
            payload_hash=payload_hash, status="in_progress",
            expire_at=_now() + __import__("datetime").timedelta(seconds=ttl_sec),
        )
        self.insert(entity)
        return IdemLease(idem_key=idem_key, acquired=True, status="in_progress",
                         payload_hash=payload_hash), False

    def mark_done(self, idem_key: str, result_ref: str) -> None:
        row = self.get_by_key(idem_key)
        if row:
            row.status = "done"
            row.result_ref = result_ref
            self.update(row)

    def release(self, idem_key: str) -> None:
        row = self.get_by_key(idem_key)
        if row:
            row.status = "released"
            self.update(row)


__all__ = [
    "UserRepository", "RoleRepository", "PermissionRepository", "DataScopeRepository",
    "SessionRepository", "ToolRepository", "AuditRepository", "KbRepository",
    "WatermarkRepository", "ConfigRepository", "FeedbackRepository",
    "WriteRequestRepository", "IdempotencyRepository",
]
