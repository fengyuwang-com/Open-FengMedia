"""建索引：解析→私密过滤→分块→bge-m3 嵌入→Chroma 持久化（断点续跑+增量）。

增量规则：Document.content_sha（全文 sha256 前 16）与 progress.json 里存的
指纹对比 —— new 首建、changed 删旧 chunk 重建、unchanged 跳过、
源删除（saved 有、本轮解析无）清库。同一命令重跑即增量，无需区分新旧文档。

用法: python scripts/build_index.py [--domains yuanbao,doubao,...] [--limit N]
用法: python scripts/build_index.py --stats
用法: python scripts/build_index.py --status   # 只读：报 new/changed/unchanged/deleted，不建模不写库
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.common_types import Chunk
from src.ingest.parser import iter_domain, load_text_domain
from src.paths import AIFENG_ROOT, resolve_domain
from src.privacy.filter import sanitize

ROOT = AIFENG_ROOT
INDEX_DIR = ROOT / "data" / "index"
PROGRESS = ROOT / "data" / "index" / "progress.json"
REJECT_LOG = ROOT / "data" / "raw" / "reject_log.jsonl"
CHUNK_TARGET, CHUNK_OVERLAP = 400, 50

DOMAINS = {
    "yuanbao": resolve_domain("yuanbao"),
    "doubao": resolve_domain("doubao"),
    "deepseek": resolve_domain("deepseek"),
    "gemini": resolve_domain("gemini"),
    "essay": resolve_domain("essay"),
    "linkedin": resolve_domain("linkedin"),
    "persona": resolve_domain("persona"),
}


def chunk_doc(doc) -> list[Chunk]:
    chunks = []
    n = 0
    for turn in doc.turns:
        if turn.speaker == "ai":
            continue  # 防污染：AI 发言一律不入索引
        source = "material" if turn.speaker == "material" else ("speech" if turn.speaker == "feng" else "author")
        text = turn.text
        for start in range(0, max(len(text), 1), CHUNK_TARGET - CHUNK_OVERLAP):
            piece = text[start:start + CHUNK_TARGET]
            if len(piece) < 30 and start > 0:
                break
            chunks.append(Chunk(
                chunk_id=f"{doc.doc_id}-{n}", doc_id=doc.doc_id, domain=doc.domain,
                date=doc.date, speaker=turn.speaker, source=source, text=piece,
            ))
            n += 1
    return chunks


def load_progress():
    return json.loads(PROGRESS.read_text("utf-8")) if PROGRESS.exists() else {}


def save_progress(p):
    PROGRESS.parent.mkdir(parents=True, exist_ok=True)
    PROGRESS.write_text(json.dumps(p, ensure_ascii=False), "utf-8")


def classify_docs(docs, saved: dict):
    """按 content_sha 把本轮文档分成 new / changed / unchanged。

    saved: progress.json 里 {doc_id: sha}。返回 (to_build, counts)，
    to_build 只含 new + changed。
    """
    to_build, counts = [], {"new": 0, "changed": 0, "unchanged": 0}
    for doc in docs:
        old = saved.get(doc.doc_id)
        if old is None:
            counts["new"] += 1
            to_build.append(doc)
        elif old != doc.content_sha:
            counts["changed"] += 1
            to_build.append(doc)
        else:
            counts["unchanged"] += 1
    return to_build, counts


def purge_doc(col, doc_id: str):
    """删掉某 doc_id 的全部旧 chunk（changed 重建 / deleted 清理用）。"""
    got = col.get(where={"doc_id": doc_id}, include=[])
    ids = got.get("ids") or []
    for i in range(0, len(ids), 2000):
        col.delete(ids=ids[i:i + 2000])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--domains", default="persona,essay,linkedin,yuanbao,deepseek,gemini,doubao")
    ap.add_argument("--limit", type=int, default=0, help="每域最多处理篇数（调试用）")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--threads", type=int, default=0, help="限制 CPU 线程数（如 2，避免占满机器）")
    ap.add_argument("--status", action="store_true", help="只读：报各域 new/changed/unchanged/deleted，不建模不写库")
    args = ap.parse_args()

    if args.threads:
        import torch
        torch.set_num_threads(args.threads)

    import chromadb

    if args.stats:
        client = chromadb.PersistentClient(str(INDEX_DIR))
        for c in client.list_collections():
            print(c.name, c.count())
        return

    if args.status:
        # 只读增量状态：不加载模型、不写库 —— 文稿更新了多少一目了然
        progress = load_progress()
        for domain in args.domains.split(","):
            domain = domain.strip()
            root = DOMAINS.get(domain)
            if not root or not root.exists():
                print(f"[skip] {domain}: 路径不存在")
                continue
            docs = (list(iter_domain(domain, root)) if domain in {"yuanbao", "doubao", "deepseek", "gemini"}
                    else load_text_domain(domain, root))
            if args.limit:
                docs = docs[:args.limit]
            saved = progress.get(domain, {}).get("fp", {})
            done = set(progress.get(domain, {}).get("docs", []))
            cur_ids = {d.doc_id for d in docs}
            note = ""
            if not saved and done:
                # 迁移口径与建库一致：老 progress 无指纹，已建过的按现状视为 unchanged
                for doc in docs:
                    if doc.doc_id in done:
                        saved[doc.doc_id] = doc.content_sha
                note = "（迁移口径：已建按现状视为unchanged，改动从下轮检出）"
            _, counts = classify_docs(docs, saved)
            # deleted 以 done 名单为准（排除目录扩大后，旧来源残留也在此现身；fp 只管指纹不管名单）
            deleted_ids = sorted((set(done) | set(saved)) - cur_ids)
            print(f"[{domain}] new={counts['new']} changed={counts['changed']} "
                  f"unchanged={counts['unchanged']} deleted={len(deleted_ids)} (共 {len(docs)} 篇){note}")
            for gid in deleted_ids[:10]:
                print(f"    deleted: {gid}")
            if len(deleted_ids) > 10:
                print(f"    ...还有 {len(deleted_ids) - 10} 篇")
        return

    import chromadb.errors
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("BAAI/bge-m3", device="cpu")
    client = chromadb.PersistentClient(str(INDEX_DIR))

    def _open_collection(name: str):
        """取集合：先 get，缺失才 create。

        2026-09-09 根因（chromadb 1.5.9 / Win11 / codex-runtime python 3.12.13）：
        RustBindingsAPI.get_or_create_collection 无条件走 bindings.create_collection，
        新建集合即 Windows access violation；get/list/query/upsert/delete 旧集合全正常。
        此处只为存量 7 域服务：域缺失属异常，直接抛错不自动建，不再碰崩溃路径。
        """
        try:
            return client.get_collection(name)
        except (chromadb.errors.NotFoundError, chromadb.errors.InvalidCollectionException):
            raise RuntimeError(f"集合缺失不自动建（防原生崩溃）：{name}，先人工核查索引目录。")
    progress = load_progress()
    reject_log = REJECT_LOG.open("a", encoding="utf-8")

    for domain in args.domains.split(","):
        domain = domain.strip()
        root = DOMAINS.get(domain)
        if not root or not root.exists():
            print(f"[skip] {domain}: 路径不存在")
            continue
        col = _open_collection(f"feng_{domain}")
        saved = progress.get(domain, {}).get("fp", {})
        done = set(progress.get(domain, {}).get("docs", []))
        n_done = n_chunks = n_reject = n_new = n_chg = n_del = 0
        t0 = time.time()
        docs = (list(iter_domain(domain, root)) if domain in {"yuanbao", "doubao", "deepseek", "gemini"}
                else load_text_domain(domain, root))
        if args.limit:
            docs = docs[:args.limit]
        cur_ids = {d.doc_id for d in docs}
        # 源已删 → 清库（防幽灵 chunk；以 done 名单为准，排除目录扩大致旧来源残留也能清）
        gone_ids = sorted((done | set(saved)) - cur_ids)
        if gone_ids:
            print(f"[{domain}] 待清 {len(gone_ids)} 篇（逐篇删，日志慢属正常）…", flush=True)
        for gone in gone_ids:
            purge_doc(col, gone)
            done.discard(gone)
            n_del += 1
            if n_del % 20 == 0:
                print(f"[{domain}] 已清 {n_del}/{len(gone_ids)} …", flush=True)
        to_build, counts = classify_docs(docs, saved)
        # 迁移：老 progress 只有 docs 名单、无指纹 —— 已建过的按现状种子指纹、不重建
        # （升级前最后一次全量即基准；升级后的改动从下一轮正常检出）
        if not saved and done:
            for doc in docs:
                if doc.doc_id in done:
                    saved[doc.doc_id] = doc.content_sha
            print(f"[{domain}] 迁移：已建文档种子指纹（跳过重建，改动从下轮检出）", flush=True)
            to_build, counts = classify_docs(docs, saved)
        n_new, n_chg = counts["new"], counts["changed"]
        fp = dict(saved)
        for doc in to_build:
            if saved.get(doc.doc_id) is not None:
                purge_doc(col, doc.doc_id)  # changed：删旧重建
            done.add(doc.doc_id)
            chunks = chunk_doc(doc)
            kept, batch_ids, batch_meta = [], [], []
            for ch in chunks:
                clean, findings = sanitize(ch.text)
                if not clean:  # 命中私密 → 整块剔除
                    n_reject += 1
                    reject_log.write(json.dumps({"doc_id": ch.doc_id, "kind": findings[0].kind}, ensure_ascii=False) + "\n")
                    continue
                ch.text = re.sub(r"\s+", " ", clean).strip()
                if ch.text:
                    kept.append(ch)
                    batch_ids.append(ch.chunk_id)
                    batch_meta.append({"doc_id": ch.doc_id, "domain": ch.domain, "date": ch.date or "",
                                       "speaker": ch.speaker, "source": ch.source})
            if kept:
                embs = model.encode([c.text for c in kept], batch_size=16, normalize_embeddings=True)
                docs_all = [c.text for c in kept]
                # Chroma 单次 upsert 有批量上限（实测约 5461），超大篇章必须切片写入
                for i in range(0, len(kept), 2000):
                    j = i + 2000
                    col.upsert(ids=batch_ids[i:j], documents=docs_all[i:j],
                               metadatas=batch_meta[i:j], embeddings=embs[i:j].tolist())
            fp[doc.doc_id] = doc.content_sha
            n_done += 1
            n_chunks += len(kept)
            if n_done % 50 == 0:
                progress[domain] = {"docs": sorted(done), "fp": fp}
                save_progress(progress)
                print(f"[{domain}] {n_done}/{len(to_build)} docs, {n_chunks} chunks, "
                      f"{n_reject} rejected, {time.time()-t0:.0f}s", flush=True)
        progress[domain] = {"docs": sorted(done), "fp": fp}
        save_progress(progress)
        print(f"[done] {domain}: new={n_new} changed={n_chg} deleted={n_del} "
              f"unchanged={counts['unchanged']}, +{n_chunks} chunks, {n_reject} 私密剔除, {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
