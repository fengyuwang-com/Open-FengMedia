#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W1 二期扩量续爬：按分类全翻页拉索引，diff 已爬 source_url，只补爬缺失公司。

复用 leads_crawl.py 的 fetch/parse_company/DELAY。输出追加到今日 raw jsonl。
只收公司公开信息；限速 1 req/2s；不改任何清洗/导入逻辑。
用法：python pipeline/leads_crawl_resume.py [--only CATEGORY_KEY] [--max N]
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from leads_crawl import BASE, DELAY, PROJECT, fetch, parse_company  # noqa: E402

# 分类 -> (显示名, 已探明最后页码 index 含 0 页；0 页失败即跳过)
CATEGORIES = {
    "electronics": ("Electronics_&_Electricals", 18),
    "garment": ("Garment,_Textiles_&_Accessories", 17),
    "giftware": ("Giftware,_Premium_&_Hobbies", 6),
    "toys": ("Toys_&_Sporting_Goods", 6),
    "timepiece": ("Timepiece", 4),
    "household": ("Household_&_Home_Decoration_Products", 8),
}

LINK_RE = re.compile(r'href="(/[A-Za-z0-9_%().&,-]+)"')
SKIP_PREFIX = ("/Category", "/Index", "/Main_Page", "/Special", "/Hong_Kong", "/index.php")


def list_all(cat_path: str, last_page: int) -> list[str]:
    urls, seen = [], set()
    for p in range(last_page):
        page_url = f"{BASE}/{cat_path}" if p == 0 else f"{BASE}/{cat_path}/{p}"
        h = fetch(page_url)
        if not h:
            print(f"[index] page {p} fetch fail, skip", flush=True)
            continue
        for u in LINK_RE.findall(h):
            if u.startswith(SKIP_PREFIX) or u in seen:
                continue
            seen.add(u)
            urls.append(f"{BASE}{u}")
        time.sleep(DELAY)
    return urls


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="只跑某个分类 key（默认全部）")
    ap.add_argument("--max", type=int, default=0, help="本次最多补爬条数（0=不限）")
    args = ap.parse_args()

    out_dir = PROJECT / "content" / "leads" / "raw" / "mingluji"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{date.today().isoformat()}.jsonl"

    existing = set()
    if out_file.exists():
        for line in open(out_file, encoding="utf-8"):
            try:
                existing.add(json.loads(line)["source_url"])
            except Exception:
                pass
    print(f"[resume] existing raw records: {len(existing)}", flush=True)

    keys = [args.only] if args.only else list(CATEGORIES)
    budget = args.max
    for key in keys:
        cat_path, last_page = CATEGORIES[key]
        cat_name = urllib.parse.unquote(cat_path)
        print(f"[resume] ==== category {cat_name}: index pages 0-{last_page-1} ====", flush=True)
        listing = list_all(cat_path, last_page)
        missing = [u for u in listing if u not in existing]
        print(f"[resume] listing={len(listing)} missing={len(missing)}", flush=True)
        ok = 0
        with open(out_file, "a", encoding="utf-8") as f:
            for i, url in enumerate(missing, 1):
                if budget and i > budget:
                    break
                rec = parse_company(url, cat_name)
                if rec:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                    ok += 1
                if i % 25 == 0 or i == len(missing):
                    print(f"[resume] {cat_name} {i}/{len(missing)} fetched, {ok} parsed", flush=True)
                time.sleep(DELAY)
                existing.add(url)
        print(f"[resume] category {cat_name} done: +{ok} records", flush=True)
        if budget and len(missing) >= budget:
            break
    print("[resume] ALL DONE", flush=True)


if __name__ == "__main__":
    main()
