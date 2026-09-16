"""P0 冒烟测试：防污染丢弃、私密过滤、分块、闸门。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.common_types import Document, Turn
from src.ingest.reader import keep_feng_turns
from src.privacy.filter import sanitize
from src.persona.prompt import gate_a, gate_b


def test_anti_pollution():
    doc = Document("d1", "yuanbao", None, [Turn("feng", "我的观点"), Turn("ai", "AI的回答"), Turn("material", "粘贴材料")])
    chunks = keep_feng_turns(doc)
    assert [c.speaker for c in chunks] == ["feng", "material"]
    assert all(c.speaker != "ai" for c in chunks)


def test_privacy():
    clean, findings = sanitize("正常讨论")
    assert clean == "正常讨论" and not findings
    dirty, findings = sanitize("身份证 110101199003078515")
    assert dirty == "" and findings[0].kind == "id_card"


def test_chunking():
    from scripts.build_index import chunk_doc
    doc = Document("d2", "essay", "2026-01-01", [Turn("author", "字" * 1000)])
    chunks = chunk_doc(doc)
    assert len(chunks) >= 2 and all(len(c.text) <= 450 for c in chunks)


def test_gates():
    assert gate_a([]) is True
    ans, _ = gate_b("回复里带了 13800138000 电话")
    assert "[REDACTED:phone]" in ans
