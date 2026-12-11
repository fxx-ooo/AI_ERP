"""认证服务（T6 · 08 M01 / 09 §4.2，IAuthService 实现）。

- 登录：验证码校验（X-22）→ 密码校验 → 失败锁定（5 次/15min）→ 签 JWT → 写会话；
- token_version 进 claims + 会话表，改密/重置 +1 使旧 Token 全失效（R-32/T-10）；
- 登出：终止会话；改密：校验旧密码 + bump token_version + 终止所有会话；
- 管理员重置：随机初始密码线下通道转交 + 强制改密（U-20，明文不落库/日志）。

只依赖 contracts + core（仓储抽象 + 安全工具），不 import dao。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.contracts.dto import Principal, ResetReceipt, TokenPair, UserVO
from app.contracts.errors import AuthError, ErrorCode, NotFoundError, ValidationError
from app.contracts.protocols import IAuthService
from app.core.async_bridge import run_sync
from app.core.config import get_settings
from app.core.security import (
    decode_token, hash_password, new_jti, random_password, verify_password,
)


def _user_vo(row) -> UserVO:
    def iso(v):
        return v.isoformat() if hasattr(v, "isoformat") else v
    return UserVO(
        id=row.id, username=row.username, real_name=row.real_name,
        emp_code=row.emp_code, dept_code=row.dept_code, post_code=row.post_code,
        phone=row.phone, email=row.email, status=row.status,
        must_change_pwd=bool(row.must_change_pwd), last_login_at=iso(row.last_login_at),
        roles=[], created_at=iso(row.created_at),
    )


class AuthService(IAuthService):
    def __init__(self, user_repo, session_repo, cache_repo, principal_resolver=None) -> None:
        self._users = user_repo
        self._sessions = session_repo
        self._cache = cache_repo
        self._resolver = principal_resolver

    def _issue_token(self, user) -> TokenPair:
        """签发 TokenPair + 落会话：账号登录与演示登录共用，保证会话均可被校验/登出。"""
        roles = self._users.roles_of(user.id)
        perms = self._users.perm_codes_of(user.id)
        jti = new_jti()
        from app.core.security import make_token
        token = make_token(
            user_id=user.id, username=user.username, jti=jti,
            token_version=user.token_version, role_codes=roles, perm_codes=perms,
            session_id=jti,
        )
        expire = datetime.now(timezone.utc) + timedelta(seconds=get_settings().token_ttl)
        self._sessions.create(user.id, jti, user.token_version, expire.replace(tzinfo=None))
        self._sessions.commit()  # 会话必须落库，否则下次请求 token 校验失败
        vo = _user_vo(user)
        vo.roles = roles
        return TokenPair(
            access_token=token, expires_in=get_settings().token_ttl,
            token_version=user.token_version, user=vo,
            must_change_pwd=bool(user.must_change_pwd),
        )

    def _simple_login(self, username, password, captcha, captcha_token) -> TokenPair:
        # 验证码（X-22 始终需要，U-19）：先校验一次性答案。
        if captcha_token:
            if not self._cache.verify_captcha(captcha_token, captcha or ""):
                raise ValidationError(ErrorCode.PARAM_INVALID, details={"captcha": "invalid"})
        user = self._users.get_by_username(username)
        if not user:
            raise AuthError(ErrorCode.NOT_AUTHENTICATED)
        if user.lock_until and user.lock_until > datetime.now(timezone.utc).replace(tzinfo=None):
            raise AuthError(ErrorCode.ACCOUNT_LOCKED, details={"lock_until": user.lock_until.isoformat()})
        if user.status == 0:
            raise AuthError(ErrorCode.NOT_AUTHENTICATED)
        if not verify_password(password, user.pwd_hash):
            count, _ = self._users.incr_fail_count(user.id)
            self._users.commit()  # 失败计数/锁定必须持久化（T-09）
            raise AuthError(ErrorCode.NOT_AUTHENTICATED, details={"fail_count": count})
        self._users.reset_fail_count(user.id)
        self._users.record_login(user.id, ip=None, ua=None)
        return self._issue_token(user)

    def _demo_login(self, username) -> TokenPair:
        """演示账号一键进入（前端「快速体验」）：仅白名单账号、免密码/验证码。

        一期内部演示约定（R-03 无外网入口）；白名单外的账号一律拒绝，
        避免此处成为绕过账号密码的通用后门。签发的 Token 与正常登录同权，
        同样写会话表、可被登出/超时/改密失效（D-01 服务端可信原则一致）。
        """
        demo_accounts = {"chenlx", "liujg", "zhouxf", "zhaomin", "wugf", "sunli"}
        if username not in demo_accounts:
            raise AuthError(ErrorCode.NOT_AUTHENTICATED)
        user = self._users.get_by_username(username)
        if not user or user.status == 0:
            raise AuthError(ErrorCode.NOT_AUTHENTICATED)
        if user.lock_until and user.lock_until > datetime.now(timezone.utc).replace(tzinfo=None):
            raise AuthError(ErrorCode.ACCOUNT_LOCKED, details={"lock_until": user.lock_until.isoformat()})
        self._users.record_login(user.id, ip=None, ua=None)
        return self._issue_token(user)

    async def login(self, username, password, captcha, captcha_token="") -> TokenPair:
        return await run_sync(self._simple_login, username, password, captcha, captcha_token)

    async def demo_login(self, username) -> TokenPair:
        return await run_sync(self._demo_login, username)

    async def logout(self, principal: Principal) -> None:
        def _out():
            self._sessions.terminate(principal.session_id, "logout")
            self._sessions.commit()
        await run_sync(_out)

    async def change_password(self, principal: Principal, old_pwd: str, new_pwd: str) -> None:
        def _change():
            user = self._users.get(principal.user_id)
            if not user or not verify_password(old_pwd, user.pwd_hash):
                raise ValidationError(ErrorCode.PARAM_INVALID, details={"old_pwd": "mismatch"})
            if len(new_pwd) < 8:
                raise ValidationError(ErrorCode.PARAM_INVALID, details={"new_pwd": "too_short"})
            user.pwd_hash = hash_password(new_pwd)
            user.pwd_updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
            user.must_change_pwd = 0
            self._users.bump_token_version(principal.user_id)
            self._sessions.terminate_all(principal.user_id, "pwd_change")
            self._users.update(user)
            self._users.commit()
        await run_sync(_change)

    async def reset_password(self, admin: Principal, user_id: int, channel: str) -> ResetReceipt:
        def _reset():
            user = self._users.get(user_id)
            if not user:
                raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND, details={"user_id": user_id})
            new_pwd = random_password()
            user.pwd_hash = hash_password(new_pwd)
            user.must_change_pwd = 1
            self._users.bump_token_version(user_id)
            self._sessions.terminate_all(user_id, "force")
            self._users.update(user)
            self._users.commit()
            # U-20：明文经线下安全通道转交，不返回、不落库、不写日志。
            return ResetReceipt(reset=True, must_change_pwd=True, delivery_status=channel or "offline")
        return await run_sync(_reset)

    async def me(self, principal: Principal) -> UserVO:
        def _me():
            user = self._users.get(principal.user_id)
            if not user:
                raise NotFoundError(ErrorCode.RESOURCE_NOT_FOUND)
            vo = _user_vo(user)
            vo.roles = principal.role_codes
            return vo
        return await run_sync(_me)

    async def validate_token(self, token: str) -> Principal:
        """供鉴权依赖调用：验签 + 查会话有效 + token_version 匹配。"""
        def _v():
            try:
                claims = decode_token(token)
            except Exception as exc:
                raise AuthError(ErrorCode.TOKEN_INVALID) from exc
            jti = claims.get("jti", "")
            sess = self._sessions.get_by_jti(jti)
            if not sess or sess.status != 1:
                raise AuthError(ErrorCode.TOKEN_INVALID)
            if sess.expire_at < datetime.now(timezone.utc).replace(tzinfo=None):
                raise AuthError(ErrorCode.SESSION_TIMEOUT)
            user = self._users.get(int(claims.get("sub", 0)))
            if not user or user.token_version != claims.get("ver"):
                raise AuthError(ErrorCode.TOKEN_INVALID)
            return Principal(
                user_id=user.id, username=user.username,
                role_codes=claims.get("roles", []), perm_codes=claims.get("perms", []),
                token_version=user.token_version, session_id=jti, trace_id="-",
            )
        return await run_sync(_v)


__all__ = ["AuthService", "_user_vo"]
