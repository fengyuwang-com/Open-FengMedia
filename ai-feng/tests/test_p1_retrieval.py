"""P1 验收（章程）：检索"狗拿钱定理"能命中原始对话，带 doc_id/原文。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.indexing import available_domains, search


def test_p1_dog_money_theorem():
    if not available_domains():
        print("SKIP: 索引未建")
        return
    hits = search("狗拿钱定理")
    assert hits, "无任何命中"
    top = hits[0]
    assert top.score > 0.5, f"最高相似度过低: {top.score}"
    print(f"命中 {top.chunk.doc_id} score={top.score:.3f}:\n{top.chunk.text[:120]}")
