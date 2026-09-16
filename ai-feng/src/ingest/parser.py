"""对话导出 markdown 解析：`### [发言人]` 标记切分 turn。

适配各域：元宝/豆包/DeepSeek/Gemini 均用 `### [名]`（可带 (idx=...) 后缀）；
"我" → speaker=feng，其余 AI 名 → speaker=ai（丢弃，防人格污染）。
"""
import hashlib
import re
import zlib
from pathlib import Path

from ..common_types import Document, Turn


def _sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

TURN_RE = re.compile(r"^###\s*\[([^\]]+)\][^\n]*\n", re.M)
META_RE = re.compile(r">\s*conversation_id:\s*(\d+)")
FENG_ALIASES = {"我", "user"}


def _speaker(name: str) -> str:
    return "feng" if name.strip() in FENG_ALIASES else "ai"


def parse_conversation_md(path: Path, domain: str, root: Path | None = None) -> Document | None:
    text = path.read_text(encoding="utf-8")
    matches = list(TURN_RE.finditer(text))
    if not matches:
        return None
    m = META_RE.search(text)
    if m:
        doc_id = f"{domain}-{m.group(1)}"
    else:
        rel = str(path.relative_to(root)) if root else path.name
        doc_id = f"{domain}-{path.stem[:40]}-{zlib.crc32(rel.encode()) & 0xFFFFFF:06x}"
    turns = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        if body:
            turns.append(Turn(_speaker(m.group(1)), body))
    if not turns:
        return None
    return Document(doc_id=doc_id, domain=domain, date=None, turns=turns,
                    content_sha=_sha16("\n".join(t.text for t in turns)))


# 递归扫描排除集（2026-09-09 增量实测逐条定，防重复入库/指纹抖动）——
# persona 域：
#   chunks/      = user_messages_all.md 的等份切分（同 77 万字用户单侧全集，留根文件建一次即可）
#   slices*/     = 针对 chunks 的 AI 人格分析（含大段原文摘录，引语重复 + AI output 污染）
#   experts/     = AI 会诊报告（纯 AI 输出，按防污染铁律不入索引）
#   trunk_notes/ = 同系分析笔记
# 对话域（同 doc_id 撞车 → 指纹抖动，每次跑覆盖顺序不定）：
#   conversations_top/ = conversations/ 同一对话的另一清洗版（top 版展开深度思考，main 版截断）
#   account_旧号/      = 旧账号导出（同 conversation 两边各存一份，旧号为早期短版，主号为准）
# 不在排除集的：persona/trunk_parts/（库里 part_00-07 真身，留增量视野做 unchanged/changed 判断）
# 真新增放目录根或新目录即正常入库。
EXCLUDE_DIRS = {"chunks", "slices", "slices_v2", "experts", "trunk_notes",
                "conversations_top", "account_旧号"}


def _excluded(p: Path, root: Path) -> bool:
    try:
        rel = p.relative_to(root)
    except ValueError:
        return False
    return any(part in EXCLUDE_DIRS for part in rel.parts[:-1])


def iter_domain(domain: str, root: Path):
    for p in sorted(root.rglob("*.md")):
        if p.name.startswith("INDEX") or p.name.startswith("README"):
            continue
        if _excluded(p, root):
            continue
        doc = parse_conversation_md(p, domain, root)
        if doc and any(t.speaker == "feng" for t in doc.turns):
            yield doc


def load_text_domain(domain: str, root: Path) -> list[Document]:
    """文章类整篇单 turn 域（essay/linkedin/persona）。"""
    docs = []
    for p in sorted(root.rglob("*.md")):
        if p.name.startswith("INDEX") or p.name.startswith("README"):
            continue
        if _excluded(p, root):
            continue
        rel = str(p.relative_to(root))
        doc_id = f"{domain}-{p.stem[:40]}-{zlib.crc32(rel.encode()) & 0xFFFFFF:06x}"
        text = p.read_text(encoding="utf-8")
        docs.append(Document(doc_id=doc_id, domain=domain, date=None,
                             turns=[Turn("author", text)], content_sha=_sha16(text)))
    return docs
