#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""香港企业名单爬虫 W1 第一增量（北极星战役，docs/02-主题/08-北极星获客战役规划.md §W1）。

源：mingluji 香港工商企业名录（hongkong.mingluji.com，MediaWiki 结构，纯 HTML 可爬）。
  备选源探明情况（2026-09-11）：
  - yellow-pages.hk：403 反爬（SJN 蜜罐页），放弃
  - Cyberport company_list：403 WAF，渲染后仍跳首页，放弃
  - HKSTP /en/directory：Sitecore CognitiveSearch API payload 未知，前端 JS 无客户端代码，放弃
  - HKTDC sourcing：Next.js SPA，无 SSR 数据，放弃
  - StartmeupHK / InvestHK：无公开公司名录页

输出：content/leads/raw/mingluji/<日期>.jsonl
  每行 {company, source, category, website, email?, personalization_note?}
铁律：只收公司公开信息；联系人姓名（个人资料）不入任何字段；限速 1 req/2s。

用法：
  python pipeline/leads_crawl.py --category "Electronics_&_Electricals" --pages 1 --max-companies 120
"""
import argparse
import json
import re
import sys
import time
import urllib.request
import urllib.parse
from datetime import date
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
BASE = "https://hongkong.mingluji.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
DELAY = 2.0  # 礼貌限速：1 req / 2s

LABELS = {
    "company": r"Company Name \(公司名稱\):",
    "email": r"E-mail Box \(電子郵箱\):",
    "website": r"Website URL \(網站網址\):",
    "address": r"Address \(辦公地址\):",
    "business": r"is a Hong Kong company, its business is about",
}


def fetch(url: str, retries: int = 2) -> str:
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            if attempt == retries:
                print(f"  [warn] fetch fail {url}: {e}", file=sys.stderr)
                return ""
            time.sleep(DELAY * (attempt + 2))
    return ""


def html_to_text(h: str) -> str:
    h = re.sub(r"<script.*?</script>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<style.*?</style>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    h = h.replace("&amp;", "&").replace("&#38;", "&").replace("&gt;", ">").replace("&lt;", "<")
    return re.sub(r"\s+", " ", h)


def _after_label(text: str, label_re: str, next_label_res: list[str]) -> str:
    m = re.search(label_re, text)
    if not m:
        return ""
    start = m.end()
    end = len(text)
    for nxt in next_label_res:
        m2 = re.search(nxt, text[start:])
        if m2:
            end = min(end, start + m2.start())
    return text[start:end].strip(" .;")


def parse_company(url: str, category: str) -> dict | None:
    text = html_to_text(fetch(url))
    if not text or not re.search(LABELS["company"], text):
        return None
    company = _after_label(text, LABELS["company"], [LABELS["email"], LABELS["website"], r"Country / Area", r"Buy "])
    if not company or "N.A" in company[:6]:
        return None
    email = _after_label(text, LABELS["email"], [LABELS["website"], r"Country / Area", r"Postal Code"])
    website = _after_label(text, LABELS["website"], [r"Country / Area", r"Postal Code"])
    address = _after_label(text, LABELS["address"], [r"Telephone", r"Fax", r"E-mail Box", r"Country / Area"])
    biz = ""
    m = re.search(LABELS["business"] + r"\s*(.*?)(?:基本信息|Enterprise Information)", text)
    if m:
        biz = m.group(1).strip(" ;.")
    email = "" if email in ("N.A.", "N.A", "NA", "-") else email
    website = "" if website in ("N.A.", "N.A", "NA", "-") else website
    note_parts = [p for p in [biz, address] if p]
    return {
        "company": company,
        "source": "mingluji",
        "source_url": url,
        "category": category,
        "website": website,
        "email": email,
        "personalization_note": " | ".join(note_parts)[:400],
    }


def list_companies(cat_path: str, pages: int) -> list[str]:
    urls: list[str] = []
    seen = set()
    for p in range(pages):
        page_url = f"{BASE}/{cat_path}" if p == 0 else f"{BASE}/{cat_path}/{p}"
        h = fetch(page_url)
        if not h:
            continue
        for u in re.findall(r'href="(/[A-Za-z0-9_%().&,-]+)"', h):
            if u.startswith(("/Category", "/Index", "/Main_Page", "/Special", "/Hong_Kong", "/index.php")):
                continue
            if u in seen:
                continue
            seen.add(u)
            urls.append(f"{BASE}{u}")
        time.sleep(DELAY)
    return urls


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", default="Electronics_%26_Electricals",
                    help="mingluji 分类路径（URL 转义后），如 Electronics_%%26_Electricals")
    ap.add_argument("--pages", type=int, default=1, help="分类索引页数（每页约 499 家）")
    ap.add_argument("--max-companies", type=int, default=120, help="最多抓取的公司详情页数")
    ap.add_argument("--limit-listing", type=int, default=0, help="索引里取前 N 个公司链接（0=用 max-companies 截断）")
    ap.add_argument("--skip-listing", type=int, default=0, help="跳过索引前 N 个公司链接（分块续爬用）")
    args = ap.parse_args()

    cat_name = urllib.parse.unquote(args.category)
    listing = list_companies(args.category, args.pages)
    n = args.limit_listing or args.max_companies
    listing = listing[args.skip_listing:args.skip_listing + n]
    print(f"[crawl] listing: {len(listing)} companies to fetch (category={cat_name})")

    out_dir = PROJECT / "content" / "leads" / "raw" / "mingluji"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{date.today().isoformat()}.jsonl"

    ok = 0
    with open(out_file, "a", encoding="utf-8") as f:
        for i, url in enumerate(listing, 1):
            rec = parse_company(url, cat_name)
            if rec:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                ok += 1
            if i % 10 == 0 or i == len(listing):
                print(f"[crawl] {i}/{len(listing)} fetched, {ok} parsed")
            time.sleep(DELAY)
    print(f"[crawl] done: {ok} records -> {out_file}")


if __name__ == "__main__":
    main()
