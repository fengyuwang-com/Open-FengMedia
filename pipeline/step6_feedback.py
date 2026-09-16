#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia — 阶段6：数据回流（B站 → 选题权重）

读取已发布视频的 B站数据，更新 content/topics.json 权重字段。
加权规则（docs/09-开源生态/08-E路遗留项抽查.md §D）：按条归因——只给产生
该播放的选题（tid）加权，tid↔BV 走 queue README `A-(t\\d+)` 通道（宁缺毋错）。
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.tid_map import parse_queue_tid_bv_map

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
QUEUE = BASE / "content" / "queue" / "README.md"
TOPICS = BASE / "content" / "topics.json"
OUTPUT = BASE / "pipeline" / "output"
ROUTE_STATS = BASE / "content" / "feedback" / "route_stats.json"
BV_RE = re.compile(r"BV[a-zA-Z0-9]{10}")

# —— 按播放分档（§D 草案建议值，丰羽可调）——
# 单条 view ≥10000 → +0.3（万播线，建议=爆款线）；1000–9999 → +0.2；
# 100–999 → +0.1；<100 → +0。
VIEW_TIER1 = 10000
VIEW_TIER2 = 1000
VIEW_TIER3 = 100
WEIGHT_TIER1 = 0.3
WEIGHT_TIER2 = 0.2
WEIGHT_TIER3 = 0.1


def weight_tier(view: int) -> float:
    """单条播放分档 → 加权值（§D 草案建议值，丰羽可调）。"""
    if view >= VIEW_TIER1:
        return WEIGHT_TIER1
    if view >= VIEW_TIER2:
        return WEIGHT_TIER2
    if view >= VIEW_TIER3:
        return WEIGHT_TIER3
    return 0.0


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


def read_route_id(tid: str) -> str:
    """按 tid 读 output/<tid>/ 的 Route 标签（D7：step1 --route / D4 生成稿落盘，
    lineage 优先 meta 兜底双读）。读不到返回空串——宁缺毋错，不猜。"""
    for name in ("lineage.json", "meta.json"):
        f = OUTPUT / tid / name
        if not f.exists():
            continue
        try:
            rid = json.loads(f.read_text(encoding="utf-8")).get("route_id", "")
            if rid:
                return str(rid)
        except Exception:
            continue
    return ""


def build_route_stats(stats: dict, tid_bv: dict[str, str]) -> dict:
    """D7 per-Route 回流统计：{route_id: {videos, views, tier1/tier2/tier3 counts}}。

    只归因 tid↔BV 映得上且目录带 route_id 的视频；每次全量重算（幂等可重跑），
    与 topics.json 加权逻辑互不影响。
    """
    agg: dict[str, dict] = {}

    def bucket(rid: str) -> dict:
        return agg.setdefault(rid, {"videos": 0, "views": 0, "tier1": 0, "tier2": 0, "tier3": 0})

    for tid, bv in tid_bv.items():
        s = stats.get(bv)
        if not s:
            continue
        rid = read_route_id(tid)
        if not rid:
            continue
        view = int(s.get("view", 0))
        b = bucket(rid)
        b["videos"] += 1
        b["views"] += view
        if view >= VIEW_TIER1:
            b["tier1"] += 1
        elif view >= VIEW_TIER2:
            b["tier2"] += 1
        elif view >= VIEW_TIER3:
            b["tier3"] += 1
    return agg


def save_route_stats(agg: dict) -> None:
    """落盘 content/feedback/route_stats.json（空统计不写文件，避免空数据污染看板）。"""
    if not agg:
        return
    ROUTE_STATS.parent.mkdir(parents=True, exist_ok=True)
    ROUTE_STATS.write_text(json.dumps(agg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] per-Route 回流统计: {ROUTE_STATS}")
    for rid, b in sorted(agg.items()):
        print(f"    {rid}: 视频={b['videos']} 播放={b['views']:,} "
              f"tier1={b['tier1']} tier2={b['tier2']} tier3={b['tier3']}")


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

    # 加权选题库（§D 按条归因：只给产生该播放的选题加权，不再全库统一加）
    # tid↔BV 走 queue README `A-(t\d+)` 通道（与 step7 共用 lib/tid_map），
    # 映射不上的 tid 不计权——宁缺毋错。
    if TOPICS.exists():
        tid_bv = parse_queue_tid_bv_map(QUEUE)
        topics_data = json.loads(TOPICS.read_text(encoding="utf-8"))
        changed = []
        for t in topics_data.get("topics", []):
            tid = t.get("id") or ""
            bv = tid_bv.get(tid, "")
            s = stats.get(bv)
            if not s:
                continue  # 映射不上或无播放数据：不计权
            delta = weight_tier(s.get("view", 0))
            if delta:
                t["weight"] = t.get("weight", 1.0) + delta
                changed.append(f"{tid}({bv}, 播放{s['view']:,}) +{delta}")
        if changed:
            TOPICS.write_text(json.dumps(topics_data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[OK] 按播放分档加权 {len(changed)} 条选题:")
            for c in changed:
                print(f"    {c}")
        else:
            print("[INFO] 无可归因选题（tid↔BV 映射不上或单条播放均 <100），不加权")

    # D7: per-Route 回流统计（独立于加权逻辑，全量重算幂等）
    save_route_stats(build_route_stats(stats, parse_queue_tid_bv_map(QUEUE)))


if __name__ == "__main__":
    if "--stats" in sys.argv:
        stats_file = OUTPUT / "bilibili_stats.json"
        if stats_file.exists():
            stats = json.loads(stats_file.read_text(encoding="utf-8"))
            for bv, s in stats.items():
                print(f"{bv}: 播放={s['view']:,} 赞={s['like']} 评论={s['comment']}")
        else:
            print("还没有统计数据")
        # D7: 有 per-Route 统计则顺带展示（无文件时行为与改动前一致）
        if ROUTE_STATS.exists():
            agg = json.loads(ROUTE_STATS.read_text(encoding="utf-8"))
            print("\n=== per-Route 回流统计 ===")
            for rid, b in sorted(agg.items()):
                print(f"{rid}: 视频={b['videos']} 播放={b['views']:,} "
                      f"tier1={b['tier1']} tier2={b['tier2']} tier3={b['tier3']}")
    else:
        main()
