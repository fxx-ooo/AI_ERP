"""把 sys_kb_chunk 已有切片灌入 Milvus A/B 双索引（幂等，可重复执行）。

背景：早期种子只写了 sys_kb_document / sys_kb_chunk 元数据，未建 Milvus collection，
导致 `/kb/search/test` 永远返回空。本脚本按当前 ACTIVE_INDEX_SLOT 对应的 Embedder
重算 dense 向量，按域写入 kb_{domain}_A / kb_{domain}_B 双槽。

用法：python scripts/seed_kb_vectors.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.contracts.dto import ChunkVector, IndexContext
from app.contracts.rag import sparse_from_text
from app.core.config import get_settings
from app.core.container import _make_embedding, _make_vector
from app.dao.database import get_sys_session_factory
from app.dao.models.kb import SysKbChunk


async def main() -> int:
    session = get_sys_session_factory()()
    vector = _make_vector()
    embedder = _make_embedding()
    s = get_settings()
    try:
        rows = session.scalars(select(SysKbChunk).where(SysKbChunk.is_deleted == 0)).all()
        if not rows:
            print("[seed_kb_vectors] 无切片，请先执行知识库种子")
            return 0
        by_domain: dict[str, list[SysKbChunk]] = {}
        for r in rows:
            by_domain.setdefault(r.domain or "purchase", []).append(r)

        texts = [r.content or "" for r in rows]
        dense_all = await asyncio.to_thread(embedder.embed, texts, 0)
        dense_map = {r.chunk_id: vec for r, vec in zip(rows, dense_all)}

        total = 0
        for domain, items in sorted(by_domain.items()):
            vectors = [
                ChunkVector(
                    chunk_id=r.chunk_id, doc_id=r.doc_id, version=r.version,
                    domain=domain, chapter=r.chapter, seq_no=r.seq_no,
                    content=r.content, content_hash=r.content_hash or "",
                    dense=dense_map.get(r.chunk_id) or [],
                    sparse=sparse_from_text(r.content or ""),
                )
                for r in items
            ]
            for slot in ("A", "B"):
                model = s.embedding_a_model if slot == "A" else s.embedding_b_model
                ctx = IndexContext(
                    index_slot=slot, embedding_model=model,
                    collection_name=f"kb_{domain}_{slot}", domain=domain,
                )
                try:
                    await vector.upsert(ctx, vectors)
                    print(f"[seed_kb_vectors] {ctx.collection_name}: upsert {len(vectors)} chunks")
                    total += len(vectors)
                except Exception as exc:
                    print(f"[seed_kb_vectors] FAILED {ctx.collection_name}: {type(exc).__name__}: {exc}")
                    return 1
        print(f"[seed_kb_vectors] done, total={total}")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
