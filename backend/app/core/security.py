"""鉴权工具集（T6 · R-32 / T-08~T-14 / X-22 验证码）。

- 密码：passlib[bcrypt] 散列，明文绝不入库/落日志；
- JWT：PyJWT（python-jose 因 CVE 被替换），token_version 进 claims，改密即失效；
- 会话超时：8h（T-11）；失败锁定：5 次 / 15 分钟（T-09）；
- 验证码：X-22 零依赖 Pillow 扭曲字符图 + 一次性答案（TTL 由 Redis 侧控制，5min）。

本模块只依赖 config + 标准库 + 已锁依赖，不 import dao/services（09 §3.1）。
"""
from __future__ import annotations

import io
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

# 验证码字符集：去掉易混淆的 0/O/1/l/I。
_CAPTCHA_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def hash_password(plain: str) -> str:
    return _pwd.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _pwd.verify(plain, hashed)
    except ValueError:
        return False


def random_password(length: int = 16) -> str:
    """管理员重置用随机初始密码（U-20：线下安全通道转交，不落文档/日志）。"""
    alphabet = string.ascii_letters + string.digits + "!@#$"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def make_token(
    *, user_id: int, username: str, jti: str, token_version: int,
    role_codes: list[str], perm_codes: list[str], session_id: str,
) -> str:
    """签发 JWT；claims 不含 DataScope / scope_*（R-07）。"""
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "jti": jti,
        "ver": token_version,
        "roles": role_codes,
        "perms": perm_codes,
        "sid": session_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=s.token_ttl)).timestamp()),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """验签 + 过期校验；失败抛 jwt.PyJWTError，由上层映射 1002/1003。"""
    s = get_settings()
    return jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])


def new_jti() -> str:
    return secrets.token_hex(16)


def lock_until(fail_count: int, *, max_fail: int = 5, lock_minutes: int = 15) -> datetime | None:
    """T-09：5 次失败锁 15 分钟；未达阈值返回 None。"""
    if fail_count < max_fail:
        return None
    return datetime.now(timezone.utc) + timedelta(minutes=lock_minutes)


def generate_captcha(length: int = 4) -> tuple[str, str]:
    """X-22：Pillow 自绘扭曲字符图。返回 (验证码文本, data:image/png;base64,...)。"""
    import base64
    import random

    from PIL import Image, ImageDraw, ImageFont

    width, height = 120, 40
    text = "".join(secrets.choice(_CAPTCHA_CHARS) for _ in range(length))
    img = Image.new("RGB", (width, height), (245, 247, 250))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except OSError:
        font = ImageFont.load_default()
    for i, ch in enumerate(text):
        draw.text(
            (10 + i * 26, random.randint(4, 10)), ch, font=font,
            fill=(random.randint(20, 90), random.randint(20, 90), random.randint(20, 90)),
        )
    # 干扰线与噪点（零依赖自绘，不引第三方验证码库）。
    for _ in range(6):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        draw.line((x1, y1, x2, y2), fill=(180, 190, 200), width=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return text, "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


__all__ = [
    "hash_password", "verify_password", "random_password", "make_token", "decode_token",
    "new_jti", "lock_until", "generate_captcha",
]
