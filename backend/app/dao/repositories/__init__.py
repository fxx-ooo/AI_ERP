"""DAO Repository 包（09 §3.1）。

base.py 提供所有 Repository 的统一范式；具体业务 Repository 按 T3 分批补齐，
每个 Repository 只依赖 contracts 抽象与 core，不 import services / controllers。
"""

from app.dao.repositories.base import BaseRepository, PageSlice

__all__ = ["BaseRepository", "PageSlice"]
