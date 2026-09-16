"""ingest：语料读取与防污染丢弃（docs/02 §2）。

P0 提供框架 + 纯文本/MD 域的可用实现；对话库各域的导出格式解析器在 P1 按实际文件格式补齐。
"""
import json
from pathlib import Path

from ..common_types import Chunk, Document, Turn
from ..paths import resolve_domain

TEXT_DOMAINS = {"essay", "linkedin", "persona"}  # 整篇单 turn 域


def keep_feng_turns(doc: Document) -> list[Chunk]:
    """防污染：AI 发言一律丢弃；丰羽发言与粘贴材料保留。"""
    chunks = []
    for turn in doc.turns:
        if turn.speaker == "ai":
            continue
        source = "material" if turn.speaker == "material" else "speech"
        chunks.append(Chunk(
            chunk_id=f"{doc.doc_id}-{len(chunks)}", doc_id=doc.doc_id, domain=doc.domain,
            date=doc.date, speaker=turn.speaker, source=source, text=turn.text,
        ))
    return chunks


def load_text_domain(domain: str, root: Path) -> list[Document]:
    docs = []
    for p in sorted(root.glob("**/*.md")):
        docs.append(Document(doc_id=f"{domain}-{p.stem[:60]}", domain=domain,
                             date=None, turns=[Turn("author", p.read_text(encoding="utf-8"))]))
    return docs


def load_domain(domain: str, cfg: dict) -> list[Document]:
    roots = {
        "essay": resolve_domain("essay"),
        "linkedin": resolve_domain("linkedin"),
        "persona": resolve_domain("persona"),
    }
    if domain not in roots:
        raise NotImplementedError(f"对话域 {domain} 的导出格式解析器在 P1 实现")
    root = roots[domain]
    if not root.exists():
        return []
    return load_text_domain(domain, root)
