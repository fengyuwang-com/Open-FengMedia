#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia — 阶段6：数据回流（B站 → 选题权重）

读取已发布视频的 B站数据，更新 content/topics.json 权重字段。
数据来源:
  1. queue/README.md 里的 BV 号
  2. pipeline/output/*/meta.json（按标题搜 B站）
用法:
  python pipeline/step6_feedback.py          # 回流一次
  python pipeline/step6_feedback.py --stats  # 只看统计
"""
import json
import re
import sys
import urllib.request
import urllib.parse
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
QUEUE = BASE / "content" / "queue" / "README.md"
TOPICS = BASE / "content" / "topics.json"
OUTPUT = BASE / "pipeline" / "output"
BV_RE = re.compile(r"BV[a-zA-Z0-9]{10}")


def fetch_bilibili_stats(bvid: str) -> dict | None:
    """免登录获取 B站视频公开数据。"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://www.bilibili.com",
    })
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == 0:
                v = data["data"]["stat"]
                return {
                    "view": v.get("view", 0),
                    "like": v.get("like", 0),
                    "coin": v.get("coin", 0),
                    "share": v.get("share", 0),
                    "comment": v.get("reply", 0),
                }
    except Exception as e:
        print(f"  [WARN] B站 API ({bvid}): {e}")
    return None


def search_bilibili_bvid(title: str) -> str | None:
    """按标题搜索B站，返回第一个匹配的 BV号。"""
    query = urllib.parse.quote(title[:20])
    url = f"https://api.bilibili.com/x/web-interface/search/all/v2?keyword={query}&page=1&page_size=3"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://search.bilibili.com",
    })
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == 0:
                for result in data.get("data", {}).get("result", []):
                    for item in result.get("data", []):
                        if item.get("bvid"):
                            return item["bvid"]
    except Exception:
        pass
    return None


def find_published_bvids() -> list[dict]:
    """从 queue + output 找已发布视频的 BV号。"""
    results = []
    seen_bvids = set()

    # 来源1: queue README
    if QUEUE.exists():
        for line in QUEUE.read_text(encoding="utf-8").splitlines():
            m = BV_RE.search(line)
            if m and m.group(0) not in seen_bvids:
                seen_bvids.add(m.group(0))
                results.append({"bvid": m.group(0), "source": "queue"})

    # 来源2: output 里按标题搜 B站
    if OUTPUT.exists():
        for d in OUTPUT.iterdir():
            meta_f = d / "meta.json"
            if not meta_f.exists():
                continue
            try:
                meta = json.loads(meta_f.read_text(encoding="utf-8"))
                title = meta.get("title", "")
                if not title:
                    continue
                bvid = search_bilibili_bvid(title)
                if bvid and bvid not in seen_bvids:
                    seen_bvids.add(bvid)
                    results.append({"bvid": bvid, "title": title, "source": "search"})
                    print(f"  🔍 {title[:30]}... → {bvid}")
            except Exception:
                continue
    return results


def main():
    print("=== B站数据回流 ===\n")
    pub_items = find_published_bvids()
    if not pub_items:
        print("[INFO] 没有找到已发布视频")
        return

    bvids = [p["bvid"] for p in pub_items]
    print(f"\n[INFO] {len(bvids)} 个视频，获取播放数据...\n")

    stats = {}
    for item in pub_items[:10]:
        bv = item["bvid"]
        s = fetch_bilibili_stats(bv)
        if s:
            stats[bv] = s
            title = item.get("title", bv)
            print(f"  {bv} ({title[:25]}): 播放={s['view']:,} 赞={s['like']} 评论={s['comment']}")
        else:
            print(f"  {bv}: 获取失败")

    if not stats:
        print("\n[SKIP] 没有获取到数据")
        return

    # 保存统计
    stats_file = OUTPUT / "bilibili_stats.json"
    stats_file.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] 数据已保存: {stats_file}")

    # 加权选题库
    if TOPICS.exists():
        topics_data = json.loads(TOPICS.read_text(encoding="utf-8"))
        total_view = sum(s["view"] for s in stats.values())
        if total_view > 1000:
            for t in topics_data.get("topics", []):
                t["weight"] = t.get("weight", 1.0) + 0.1
            TOPICS.write_text(json.dumps(topics_data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[OK] 选题权重 +0.1（总播放 {total_view:,}）")


if __name__ == "__main__":
    if "--stats" in sys.argv:
        stats_file = OUTPUT / "bilibili_stats.json"
        if stats_file.exists():
            stats = json.loads(stats_file.read_text(encoding="utf-8"))
            for bv, s in stats.items():
                print(f"{bv}: 播放={s['view']:,} 赞={s['like']} 评论={s['comment']}")
        else:
            print("还没有统计数据")
    else:
        main()
