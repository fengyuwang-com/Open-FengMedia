"""共享数据结构（契约见 docs/06-模块接口约定.md）。"""
from dataclasses import dataclass, field


@dataclass
class Turn:
    speaker: str  # feng | ai | material | author
    text: str


@dataclass
class Document:
    doc_id: str
    domain: str
    date: str | None
    turns: list[Turn] = field(default_factory=list)
    content_sha: str = ""  # 全文 sha256 前 16，用于增量判断 new/changed


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    domain: str
    date: str | None
    speaker: str
    source: str  # speech | material | essay | profile
    text: str


@dataclass
class Hit:
    chunk: Chunk
    score: float
