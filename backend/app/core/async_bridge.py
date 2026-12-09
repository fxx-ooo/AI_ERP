"""async 契约 ↔ 同步 DAO 适配桥（handoff 待裁决项的落地方案②）。

背景：09 §4 的 I*Repository / IErpGateway 全部 async，但 R-30 v1.2 把 Session 改为
同步 pymysql，BaseRepository 是同步实现。为不改已确认契约（09 签名一致性优先），
本模块用 asyncio.to_thread 把同步 DAO 调用下沉到线程池，使 async 签名成立、事件循环
不被阻塞、上层代码零改动。

工程取舍：
- 每次 to_thread 都用默认线程池；同步 Session 不跨 await 共享（每个仓储实例在单次
  调用内用完即弃或由调用方显式持有），避免线程间 Session 串用。
- 纯函数/内存操作（如生成预览 hash、RRF 合并）不必过桥，直接同步调用。
- 这是"实现层适配"，不改 contracts/protocols.py 一个字符；若将来裁决改签名为 sync，
  只需删除本模块并把实现改直调，上层 Controller/Service 不受影响（R-17）。
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")


async def run_sync(fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    """把同步函数放到线程池执行并 await 结果。"""
    return await asyncio.to_thread(fn, *args, **kwargs)


async def run_sync_many(fn: Callable[..., T], items: list[tuple[tuple, dict]]) -> list[T]:
    """批量并发执行同一同步函数（如 40 工具契约测试），保序返回。"""
    return await asyncio.gather(*(run_sync(fn, *a, **kw) for a, kw in items))


__all__ = ["run_sync", "run_sync_many"]
