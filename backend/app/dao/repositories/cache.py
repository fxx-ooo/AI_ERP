"""Redis 缓存仓储（T7 · 09 §7.2 / R-24/25/28，ICacheRepository 实现）。

- query 向量缓存：emb:{A|B}:{改写后文本hash}；chunk 缓存：emb:chunk:{A|B}:{chunk_id}；
- 多轮上下文：chat:ctx:{user_id}:{session_id}，TTL 30min 滑动续期、最近 5 轮（X-21）；
- 限流计数：rate:{bucket}，INCR + EXPIRE（U-16 分级限流）；
- 验证码答案：captcha:{token}，一次性校验后即删（X-22）。

连接延迟到首次调用（redis.from_url 不握手）；不可用时抛 DataSourceError 由上层
fail-closed——绝不返回假命中冒充缓存（FR-09 S5/S6）。
"""
from __future__ import annotations

import json
from typing import Any

import redis as redis_lib

from app.contracts.dto import MessageVO
from app.contracts.errors import DataSourceError, ErrorCode
from app.core.config import get_settings

_CTX_KEY = "chat:ctx:{user_id}:{session_id}"
_QUERY_KEY = "emb:{slot}:{text_hash}"
_CHUNK_KEY = "emb:chunk:{slot}:{chunk_id}"
_CAPTCHA_KEY = "captcha:{token}"
_RATE_KEY = "rate:{bucket}"
_TASK_KEY = "task:{task_id}"


def _client() -> redis_lib.Redis:
    try:
        return redis_lib.from_url(get_settings().redis_url, decode_responses=True)
    except Exception as exc:  # 配置/URL 错误也不伪装成功
        raise DataSourceError(ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"cache_init": str(exc)}) from exc


def _guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except DataSourceError:
        raise
    except Exception as exc:
        raise DataSourceError(
            ErrorCode.ERP_SOURCE_UNAVAILABLE, details={"op": getattr(fn, "__name__", "?"), "err": str(exc)}
        ) from exc


class RedisCacheRepository:
    """ICacheRepository 同步实现；async 适配在 core/async_bridge 完成。"""

    def __init__(self) -> None:
        self._r = _client()

    # --- 向量缓存 ---
    def get_vector(self, key: str) -> list[float] | None:
        raw = _guard(self._r.get, key)
        return json.loads(raw) if raw else None

    def set_vector(self, key: str, vec: list[float], ttl: int) -> None:
        _guard(self._r.setex, key, ttl, json.dumps(vec))

    @staticmethod
    def query_key(slot: str, text_hash: str) -> str:
        return _QUERY_KEY.format(slot=slot, text_hash=text_hash)

    @staticmethod
    def chunk_key(slot: str, chunk_id: str) -> str:
        return _CHUNK_KEY.format(slot=slot, chunk_id=chunk_id)

    def get_chunks_batch(self, keys: list[str]) -> dict[str, list[float]]:
        if not keys:
            return {}
        vals = _guard(self._r.mget, keys)
        return {k: json.loads(v) for k, v in zip(keys, vals) if v}

    def set_chunks_batch(self, mapping: dict[str, list[float]], ttl: int) -> None:
        if not mapping:
            return
        pipe = self._r.pipeline()
        for k, v in mapping.items():
            pipe.setex(k, ttl, json.dumps(v))
        _guard(pipe.execute)

    # --- 会话索引（一期元数据存 Redis hash：chat:sessions:{user_id}） ---
    @staticmethod
    def _session_index_key(user_id: int) -> str:
        return f"chat:sessions:{user_id}"

    def save_session(self, user_id: int, vo: dict) -> None:
        key = self._session_index_key(user_id)
        ttl = get_settings().chat_context_ttl
        pipe = self._r.pipeline()
        pipe.hset(key, vo["session_id"], json.dumps(vo, ensure_ascii=False))
        pipe.expire(key, ttl)
        _guard(pipe.execute)

    def get_session(self, user_id: int, session_id: str) -> dict | None:
        raw = _guard(self._r.hget, self._session_index_key(user_id), session_id)
        return json.loads(raw) if raw else None

    def list_sessions(self, user_id: int) -> list[dict]:
        raw = _guard(self._r.hgetall, self._session_index_key(user_id))
        items = [json.loads(v) for v in (raw or {}).values()]
        return sorted(items, key=lambda x: x.get("created_at") or "", reverse=True)

    def delete_session(self, user_id: int, session_id: str) -> None:
        pipe = self._r.pipeline()
        pipe.hdel(self._session_index_key(user_id), session_id)
        pipe.delete(_CTX_KEY.format(user_id=user_id, session_id=session_id))
        _guard(pipe.execute)

    # --- 多轮上下文（X-21）：session_id 为字符串业务 ID（uuid[:12]） ---
    def get_context(self, session_id: str, user_id: int) -> list[MessageVO]:
        key = _CTX_KEY.format(user_id=user_id, session_id=session_id)
        raw = _guard(self._r.get, key)
        if not raw:
            return []
        return [MessageVO.model_validate(m) for m in json.loads(raw)]

    def append_context(self, session_id: str, user_id: int, msg: MessageVO, max_turns: int = 5) -> None:
        key = _CTX_KEY.format(user_id=user_id, session_id=session_id)
        raw = _guard(self._r.get, key)
        items = json.loads(raw) if raw else []
        items.append(msg.model_dump(mode="json"))
        items = items[-max_turns * 2:]  # 一问一答算一轮
        ttl = get_settings().chat_context_ttl
        _guard(self._r.setex, key, ttl, json.dumps(items, ensure_ascii=False))

    def clear_context(self, session_id: str, user_id: int) -> None:
        _guard(self._r.delete, _CTX_KEY.format(user_id=user_id, session_id=session_id))

    # --- 限流（U-16） ---
    def incr_rate(self, bucket: str, window_sec: int = 60) -> int:
        key = _RATE_KEY.format(bucket=bucket)
        pipe = self._r.pipeline()
        pipe.incr(key)
        pipe.expire(key, window_sec, nx=True)
        results = _guard(pipe.execute)
        return int(results[0])

    # --- 验证码（X-22 一次性） ---
    def save_captcha(self, token: str, answer: str, ttl: int) -> None:
        _guard(self._r.setex, _CAPTCHA_KEY.format(token=token), ttl, answer.upper())

    def verify_captcha(self, token: str, answer: str) -> bool:
        key = _CAPTCHA_KEY.format(token=token)
        expected = _guard(self._r.get, key)
        if expected and expected == answer.strip().upper():
            _guard(self._r.delete, key)  # 校验后即删，一次性
            return True
        return False

    # --- 长任务状态（KB 摄取 / 导出等服务共用）：JSON 快照 + TTL ---
    def save_task(self, task_id: str, data: dict, ttl: int) -> None:
        _guard(self._r.setex, _TASK_KEY.format(task_id=task_id), ttl,
               json.dumps(data, ensure_ascii=False))

    def get_task(self, task_id: str) -> dict | None:
        raw = _guard(self._r.get, _TASK_KEY.format(task_id=task_id))
        return json.loads(raw) if raw else None

    def delete_task(self, task_id: str) -> None:
        _guard(self._r.delete, _TASK_KEY.format(task_id=task_id))

    def set_json(self, key: str, data: dict, ttl: int) -> None:
        """通用 JSON 快照（导出清单等复用任务状态通道）。"""
        _guard(self._r.setex, key, ttl, json.dumps(data, ensure_ascii=False))

    def get_json(self, key: str) -> dict | None:
        raw = _guard(self._r.get, key)
        return json.loads(raw) if raw else None

    # --- 运维：按前缀清缓存（M08-05） ---
    def clear_prefix(self, prefix: str) -> int:
        keys = list(_guard(self._r.scan_iter, match=prefix + "*", count=500))
        if keys:
            _guard(self._r.delete, *keys)
        return len(keys)

    def cache_stats(self) -> dict[str, Any]:
        """缓存命中观测（M08-05 / R-26）。

        口径：Redis INFO stats 的 keyspace_hits/misses 是**实例级累计值**，
        非本业务独占，hit_rate 为该累计比值，仅供趋势观测，不等同于
        query/chunk 业务缓存命中率。R-26 的 80% 硬指标需业务级埋点后才能判定。
        """
        info = _guard(self._r.info, "stats")
        hits = int(info.get("keyspace_hits", 0) or 0)
        misses = int(info.get("keyspace_misses", 0) or 0)
        total = hits + misses
        return {
            "hits": hits,
            "misses": misses,
            "hit_rate": round(hits / total, 4) if total else None,
            "scope": "redis_instance_cumulative",
        }


__all__ = ["RedisCacheRepository"]
