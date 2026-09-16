#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配图自动搜罗：Wikimedia Commons（免 key，优先）+ Search King 免费图源（兜底）。

只收 Public domain / CC0 / CC BY / CC BY-SA 授权（素材纪律见项目 AGENTS.md）。

用法：
    python pipeline/img_source.py "围棋 围棋棋盘" -o tmp_imgtest -n 5
    python pipeline/img_source.py "go board game" -o proj/ppt/assets -n 3

下载结果：图片文件（slug 化命名）+ credits.json（每张图的授权/作者/来源 URL，
供 PPT caption 引用）。

====== 如何接入 make_project ======
不改 make_project.py 现有逻辑的前提下，建议在 slides 阶段（生成 PPT 前、
解析文案.md 之后）加一步配图预取：

1. 文案.md 各节尾写一行 `> 图: 关键词`（可选，多节可写多个）。
2. 在 make_project.py 中 slides 生成入口前插入类似逻辑：

    from img_source import fetch_images  # pipeline 目录内相对导入

    def prefetch_section_images(md_path: Path, assets_dir: Path) -> dict[str, list[str]]:
        \"\"\"扫描文案.md 的 `> 图: 关键词` 行，下载到 assets_dir，
        返回 {关键词: [本地文件名...]} 供 PPT 模板引用。\"\"\"
        mapping: dict[str, list[str]] = {}
        for line in md_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^>\\s*图[:：]\\s*(.+)$", line.strip())
            if not m:
                continue
            kw = m.group(1).strip()
            if kw in mapping:
                continue
            items = fetch_images(kw, assets_dir, n=3, min_size=800)
            mapping[kw] = [Path(it["file"]).name for it in items]
        credits = {}
        for kw, files in mapping.items():
            for f in files:
                credits[f] = {"keyword": kw}
        # fetch_images 已各自写 credits.json，这里可按需合并
        return mapping

   插入点：make_project.py 中调用 guizang PPT 生成之前、文案.md 解析完成之后；
   将 mapping 传给 PPT 模板（每节图片用 mapping[关键词] 里的文件名拼
   `ppt/assets/<文件名>` 引用），credits.json 保持随 assets 目录一起生成。

也可以不进代码，纯靠 PPT 生成前手动跑一条命令：
    python pipeline/img_source.py "<节关键词>" -o projects/<日期_主题>/ppt/assets -n 3
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

try:
    from pypinyin import lazy_pinyin
except ImportError:
    lazy_pinyin = None

UA = "FengMedia/1.0 (contact: local research)"


def _locate_search_king() -> str:
    """自动定位 Search-King（去硬编码）：环境变量 > 仓库并列目录 > D盘 > C盘。"""
    import os
    env = os.environ.get("SEARCH_KING", "").strip()
    if env:
        return env
    here = Path(__file__).resolve()
    for c in (here.parents[1] / "Search-King" / "scraper.py",
              here.parents[2] / "Search-King" / "scraper.py",
              Path("~/Search-King/scraper.py"),
              Path(r"~/Search-King/scraper.py")):
        if c.exists():
            return str(c)
    return r"~/Search-King/scraper.py"  # 最后兜底：给报错信息指路用


SEARCH_KING = _locate_search_king()
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

ALLOWED_LICENSE_RE = re.compile(
    r"(public domain|cc0|cc[- ]by(?!-nc)|attribution only|copyrighted free use)",
    re.IGNORECASE,
)


def _http_json(url: str) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"[img_source] HTTP 失败 {url}: {e}", file=sys.stderr)
        return None


def _clean_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _slug(text: str) -> str:
    text = (text or "img").strip().lower()
    if lazy_pinyin:
        text = "-".join(lazy_pinyin(text))
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:40] or "img"
    return slug


def _license_ok(lic: str) -> bool:
    if not lic:
        return False
    if re.search(r"cc[- ]by-nc|nd", lic, re.IGNORECASE):
        return False
    return bool(ALLOWED_LICENSE_RE.search(lic))


def _search_commons(query: str, limit: int = 20) -> list[str]:
    params = urllib.parse.urlencode({
        "action": "query", "list": "search", "srnamespace": 6,
        "srsearch": query, "srlimit": limit, "format": "json",
    })
    data = _http_json(f"{COMMONS_API}?{params}")
    if not data:
        return []
    return [it["title"] for it in data.get("query", {}).get("search", [])
            if it.get("title", "").lower().endswith((".jpg", ".jpeg", ".png"))]


def _imageinfo(titles: list[str]) -> list[dict]:
    out: list[dict] = []
    for i in range(0, len(titles), 10):
        params = urllib.parse.urlencode({
            "action": "query", "prop": "imageinfo",
            "titles": "|".join(titles[i:i + 10]),
            "iiprop": "url|size|extmetadata", "iiurlwidth": 1600,
            "format": "json",
        })
        data = _http_json(f"{COMMONS_API}?{params}")
        if not data:
            continue
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            ii = (page.get("imageinfo") or [None])[0]
            if not ii:
                continue
            meta = ii.get("extmetadata") or {}

            def mv(k: str) -> str:
                return _clean_html((meta.get(k) or {}).get("value", ""))

            out.append({
                "title": page.get("title", ""),
                "url": ii.get("thumburl") or ii.get("url", ""),
                "width": ii.get("width", 0),
                "height": ii.get("height", 0),
                "license": mv("LicenseShortName"),
                "artist": mv("Artist"),
            })
    return out


def _wikimedia_search(query: str, n: int, min_size: int) -> list[dict]:
    titles = _search_commons(query)
    results = []
    for info in _imageinfo(titles):
        if info["width"] < min_size or info["height"] < min_size:
            continue
        if not _license_ok(info["license"]):
            continue
        results.append(info)
        if len(results) >= n:
            break
    return results


def _search_king_search(query: str, out_dir: Path, n: int, min_size: int) -> list[dict]:
    """Search King 免费图源兜底；失败只 warning，不抛异常。"""
    cmd = [sys.executable, SEARCH_KING, query, "--free", "-n", "20",
           "--download", "-o", str(out_dir), "--min-size", str(min_size)]
    try:
        subprocess.run(cmd, timeout=120, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    except Exception as e:  # noqa: BLE001
        print(f"[img_source] Search King 兜底失败（忽略）: {e}", file=sys.stderr)
        return []
    # 拾取下载到 out_dir 的图片文件
    exts = {".jpg", ".jpeg", ".png"}
    files = sorted(f for f in out_dir.iterdir() if f.suffix.lower() in exts)
    before = {p.name for p in files}
    results = []
    for f in files:
        if f.name in _seen_names:
            continue
        results.append({
            "title": f.stem, "url": f"search-king:{query}",
            "width": 0, "height": 0,
            "license": "free stock (Unsplash/Pixabay/Burst, commercial OK)",
            "artist": "see source site", "local": f.name,
        })
        if len(results) >= n:
            break
    return results


_seen_names: set[str] = set()


def fetch_images(query: str, out_dir: Path, n: int = 5, min_size: int = 800) -> list[dict]:
    """组合图源搜图并下载。返回每项：
    {file: 本地路径, url, width, height, license, artist, source}
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    _seen_names.clear()
    for f in out_dir.iterdir():
        _seen_names.add(f.name)

    items = _wikimedia_search(query, n, min_size)
    source = "wikimedia-commons"
    if len(items) < n:
        items += _search_king_search(query, out_dir, n - len(items), min_size)
        if items and items[-1].get("url", "").startswith("search-king:"):
            source = "search-king"

    results: list[dict] = []
    credits: dict = {}
    slug = _slug(query)
    idx = 0
    for it in items:
        idx += 1
        ext = ".jpg"
        if "local" in it:
            # Search King 已下载好，重命名归位
            src = out_dir / it["local"]
            dst = out_dir / f"{slug}-{idx}{src.suffix.lower()}"
            if src != dst:
                shutil.move(str(src), str(dst))
            file_path = dst
            url = it["url"]
        else:
            ext = ".png" if it["url"].lower().endswith(".png") else ".jpg"
            dst = out_dir / f"{slug}-{idx}{ext}"
            if not _download(it["url"], dst):
                continue
            file_path = dst
            url = it["url"]
        entry = {
            "file": str(file_path),
            "url": url,
            "width": it.get("width", 0),
            "height": it.get("height", 0),
            "license": it.get("license", ""),
            "artist": it.get("artist", ""),
            "source": source,
        }
        results.append(entry)
        credits[file_path.name] = entry
        if len(results) >= n:
            break

    credits_path = out_dir / "credits.json"
    existing: dict = {}
    if credits_path.exists():
        try:
            existing = json.loads(credits_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    existing.update(credits)
    credits_path.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[img_source] '{query}' -> {len(results)} 张 -> {out_dir}")
    return results


def _download(url: str, dst: Path) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            dst.write_bytes(r.read())
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[img_source] 下载失败 {url}: {e}", file=sys.stderr)
        return False


def main() -> None:
    ap = argparse.ArgumentParser(description="配图自动搜罗（Wikimedia + Search King）")
    ap.add_argument("query", help="搜索关键词")
    ap.add_argument("-o", "--out", required=True, help="输出目录")
    ap.add_argument("-n", "--num", type=int, default=5)
    ap.add_argument("--min-size", type=int, default=800)
    args = ap.parse_args()
    fetch_images(args.query, Path(args.out), n=args.num, min_size=args.min_size)


if __name__ == "__main__":
    main()
