"""检索层：Chroma 真实检索；索引缺失/为空时优雅降级。

嵌入查询也走 bge-m3（CPU，~27 chunks/s 建索引、单查询毫秒级）。
"""
import threading
from pathlib import Path

from ..common_types import Hit
from ..paths import index_dir

INDEX_DIR = index_dir()
DOMAINS = ["persona", "essay", "linkedin", "yuanbao", "deepseek", "gemini", "doubao"]

_lock = threading.Lock()
_model = None
_client = None


def _get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                _model = SentenceTransformer("BAAI/bge-m3", device="cpu")
    return _model


def _get_client():
    """只读旧集合：本库 get_or_create 新建集合即原生崩溃（2026-09-09 根因）。

    服务链只准 get_collection/list/query，不准 get_or_create/create；
    建索引脚本同样只准 _open_collection（先 get，缺失抛错不建）。
    """
    global _client
    if _client is None:
        import chromadb
        _client = chromadb.PersistentClient(str(INDEX_DIR))
    return _client


def available_domains() -> list[str]:
    return [d for d in DOMAINS
            if (INDEX_DIR / "chroma.sqlite3").exists()
            and any(c.name == f"feng_{d}" for c in _get_client().list_collections())]


def search(query: str, top_k: int = 8, domains: list[str] | None = None) -> list[Hit]:
    cols = [d for d in (domains or available_domains()) if f"feng_{d}" in
            {c.name for c in _get_client().list_collections()}]
    if not cols:
        return []
    qvec = _get_model().encode([query], normalize_embeddings=True)[0].tolist()
    hits = []
    for d in cols:
        res = _get_client().get_collection(f"feng_{d}").query(
            query_embeddings=[qvec], n_results=top_k, include=["documents", "metadatas", "distances"])
        for i in range(len(res["ids"][0])):
            from ..common_types import Chunk
            md = res["metadatas"][0][i]
            hits.append(Hit(Chunk(
                chunk_id=res["ids"][0][i], doc_id=md["doc_id"], domain=md["domain"],
                date=md.get("date") or None, speaker=md["speaker"], source=md["source"],
                text=res["documents"][0][i],
            ), score=1.0 - res["distances"][0][i]))  # cosine distance → 相似度
    hits.sort(key=lambda h: -h.score)
    return hits[:top_k]
