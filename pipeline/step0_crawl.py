#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线 — 阶段0：自动选题爬取（MediaCrawler）

从B站爬取热点关键词，写入 content/topics.json 供后续流水线消费。
使用 MediaCrawler（monkey-patch 免 Chrome 依赖）。

用法:
  python pipeline/step0_crawl.py                    # 爬取默认关键词
  python pipeline/step0_crawl.py --keywords "雷军 小米"  # 指定关键词
输出: content/topics.json（追加，不覆盖）
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
MC_DIR = BASE / "tools" / "mediacrawler"
TOPICS_FILE = BASE / "content" / "topics.json"
TOPICS_DATA_DIR = MC_DIR / "data" / "bili" / "search"

# 默认爬取关键词（财经+科技+热点）
DEFAULT_KEYWORDS = [
    "雷军", "小米汽车", "商业真相", "科技热点",
    "财经分析", "互联网", "创业", "投资",
]

# 禁爬词（避免敏感/低质内容）
BAN_WORDS = {"赌博", "色情", "诈骗", "私服", "外挂", "代练"}


def load_existing_topics() -> list[dict]:
    """读取已有 topics.json。"""
    if TOPICS_FILE.exists():
        try:
            data = json.loads(TOPICS_FILE.read_text(encoding="utf-8"))
            return data.get("topics", [])
        except Exception:
            pass
    return []


def save_topics(topics: list[dict]):
    """保存 topics.json（去重后）。"""
    TOPICS_FILE.parent.mkdir(parents=True, exist_ok=True)
    # 按 title 去重
    seen = set()
    deduped = []
    for t in topics:
        key = t.get("title", "")
        if key and key not in seen:
            seen.add(key)
            deduped.append(t)
    TOPICS_FILE.write_text(
        json.dumps({"topics": deduped, "updated_at": datetime.now().isoformat(timespec="seconds")},
                    ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] topics.json 已更新: {len(deduped)} 条（去重后）")


def crawl_bili_search(keyword: str) -> list[dict]:
    """用 MediaCrawler 爬B站搜索结果，返回标题列表。"""
    print(f"[..] 爬取B站: {keyword}")

    # 保存原目录，切到 MediaCrawler 目录运行
    orig_cwd = os.getcwd()
    os.chdir(str(MC_DIR))

    try:
        # 用 subprocess 调用 MediaCrawler 的 monkey-patch 启动器
        # run_mc.py 不能直接从外部调用，需要构造启动命令
        cmd = [
            sys.executable, "-c",
            f"""
import sys, os
sys.path.insert(0, '{MC_DIR}')
os.chdir('{MC_DIR}')
import config
config.ENABLE_CDP_MODE = False
config.ENABLE_GET_WORDCLOUD = False

from playwright.async_api import BrowserType
_orig = BrowserType.launch_persistent_context
async def _patched(self, user_data_dir=None, **kwargs):
    kwargs.pop("channel", None)
    if user_data_dir and "browser_data" in str(user_data_dir):
        os.makedirs(user_data_dir, exist_ok=True)
    return await _orig(self, user_data_dir=user_data_dir, **kwargs)
BrowserType.launch_persistent_context = _patched

import asyncio, main as mc_main
sys.argv = ['', '--platform', 'bili', '--type', 'search', '--keywords', '{keyword}',
            '--start', '1', '--lt', 'cookie', '--headless', 'true',
            '--save_data_option', 'json', '--get_comment', 'false']
asyncio.run(mc_main.main())
""",
        ]
        r = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            timeout=120, cwd=str(MC_DIR),
        )
        if r.returncode != 0:
            print(f"  [WARN] MediaCrawler exit={r.returncode}")
            # 有时虽然报错但数据已经写入

    except subprocess.TimeoutExpired:
        print(f"  [WARN] MediaCrawler 超时 (>120s)")
    except Exception as e:
        print(f"  [WARN] MediaCrawler 异常: {e}")
    finally:
        os.chdir(orig_cwd)

    # 读取爬取结果
    return parse_crawl_results(keyword)


def parse_crawl_results(keyword: str) -> list[dict]:
    """解析 MediaCrawler 的 JSON 输出。"""
    results = []

    # 搜索 data/bili/search/ 目录下最新的 JSON 文件
    search_dir = MC_DIR / "data" / "bili" / "search"
    if not search_dir.exists():
        return results

    json_files = sorted(search_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not json_files:
        return results

    latest = json_files[0]
    try:
        data = json.loads(latest.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else data.get("data", data.get("items", []))
        for item in items[:20]:
            title = item.get("title", "") or item.get("note_title", "")
            if not title:
                continue
            # 清理 HTML 标签
            title = re.sub(r"<[^>]+>", "", title).strip()
            if not title or len(title) < 4:
                continue
            # 过滤禁词
            if any(bw in title for bw in BAN_WORDS):
                continue
            results.append({
                "title": title,
                "source": "bili_search",
                "keyword": keyword,
                "bvid": item.get("bvid", ""),
                "view": item.get("stat", {}).get("view", 0) if isinstance(item.get("stat"), dict) else 0,
                "crawled_at": datetime.now().isoformat(timespec="seconds"),
            })
    except Exception as e:
        print(f"  [WARN] 解析失败: {e}")

    print(f"  → {len(results)} 条结果")
    return results


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--keywords", nargs="*", default=None, help="自定义关键词列表")
    args = p.parse_args()

    keywords = args.keywords or DEFAULT_KEYWORDS
    print(f"=== 选题爬取: {len(keywords)} 个关键词 ===\n")

    # 读取已有
    existing = load_existing_topics()
    existing_titles = {t.get("title", "") for t in existing}
    print(f"[INFO] 已有 {len(existing)} 条选题\n")

    new_topics = []
    for kw in keywords:
        results = crawl_bili_search(kw)
        for r in results:
            if r["title"] not in existing_titles:
                new_topics.append(r)
                existing_titles.add(r["title"])

    if not new_topics:
        print("\n[INFO] 没有新选题（全部重复或禁词）")
        return

    # 追加到 topics.json
    all_topics = existing + new_topics
    save_topics(all_topics)
    print(f"\n[OK] 新增 {len(new_topics)} 条选题")
    for t in new_topics[:5]:
        print(f"  • {t['title']}")
    if len(new_topics) > 5:
        print(f"  ... 还有 {len(new_topics) - 5} 条")


if __name__ == "__main__":
    main()
