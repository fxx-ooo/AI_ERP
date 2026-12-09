"""ORM → DTO 映射纯函数（X-16 共享内核下沉）。

放在 core 而非 services，避免同级 Service 互调（dep_check）。
接收 ORM 行（duck typing），输出 pydantic VO；无 IO、无副作用。
"""
from __future__ import annotations

from app.contracts.dto import UserVO


def iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def user_vo(row) -> UserVO:
    return UserVO(
        id=row.id, username=row.username, real_name=row.real_name,
        emp_code=row.emp_code, dept_code=row.dept_code, post_code=row.post_code,
        phone=row.phone, email=row.email, status=row.status,
        must_change_pwd=bool(row.must_change_pwd), last_login_at=iso(row.last_login_at),
        roles=[], created_at=iso(row.created_at),
    )


__all__ = ["user_vo", "iso"]
