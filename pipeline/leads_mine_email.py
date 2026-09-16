#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""企业官网二次挖邮箱（W1 第一增量补充）。

输入：content/leads/cleaned/<日期>.jsonl 中 email 为空但有 website 的条目
输出：content/leads/cleaned/<日期>-mined.jsonl（同 schema，source="website_mining"）

挖法：逐站访问首页及常见联系页路径（存在才试），正则抽 mailto: 与页面文本邮箱。
口径与 leads_clean.py 一致（PDPO 6A 部，公司名义邮箱）：
- 域名必须与官网同域或其子域（免费邮箱/人名域丢弃）；
- 公共邮箱域黑名单同 leads_clean；职务前缀白名单/人名兜底同 leads_clean；
- MX 存活校验同 leads_clean。
纯标准库，限速 2s/请求，超时 10s。
"""
import argparse
import json
import re
import sys
import time
import urllib.request
import urllib.error
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse

PROJECT = Path(__file__).resolve().parent.parent

# —— 与 leads_clean.py 同口径 ——
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PRIVATE_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.com.hk", "ymail.com",
    "hotmail.com", "hotmail.com.hk", "outlook.com", "live.com", "live.hk",
    "msn.com", "icloud.com", "me.com", "aol.com", "mail.com", "protonmail.com",
    "163.com", "126.com", "qq.com", "foxmail.com", "sina.com", "sina.com.hk",
    "sohu.com", "aliyun.com",
}
ROLE_LOCAL_RE = re.compile(
    r"^(info|enquir(?:y|ies)|enquiry|sales|marketing|admin|administration|contact|hello|"
    r"service|services|support|customercare|customerservice|cs|care|help|office|"
    r"enq|inquiry|enquire|biz|business|export|marketing1|sale|order|orders|pr|media|"
    r"hr|recruit|recruitment|account|accounts|finance|reception|general|main|mail|team)\b",
    re.I,
)
NAME_LOCAL_RE = re.compile(r"^[a-z]{3,15}[0-9]{0,3}$", re.I)

# 页面中抽邮箱：mailto 优先，另配页面文本
MAILTO_RE = re.compile(r"mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", re.I)
TEXT_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")

COMMON_PATHS = ["", "/contact", "/contact-us", "/contactus", "/about",
                "/about-us", "/aboutus", "/關於", "/聯絡", "/聯絡我們", "/en/contact"]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DELAY = 2.0
TIMEOUT = 10


def registered_domain(host: str) -> str:
    """粗糙的注册域：取最后两段（HK 站点足够）。"""
    parts = host.lower().split(":")[0].split(".")
    if len(parts) >= 2:
        # 处理常见双段后缀
        two_part = {"com.hk", "org.hk", "net.hk", "edu.hk", "gov.hk", "idv.hk",
                    "co.uk", "com.cn", "com.tw"}
        last2 = ".".join(parts[-2:])
        if last2 in two_part and len(parts) >= 3:
            return ".".join(parts[-3:])
        return last2
    return host.lower()


def same_site(email_domain: str, site_host: str) -> bool:
    """邮箱域与官网同注册域（或为其子域）才收。"""
    ed = registered_domain(email_domain)
    return ed != "" and ed == registered_domain(site_host)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-HK,zh;q=0.9,en;q=0.8",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = resp.read(1_500_000)
            charset = resp.headers.get_content_charset() or "utf-8"
            return data.decode(charset, errors="replace")
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        return ""


def extract_emails(html: str) -> list:
    found = []
    for m in MAILTO_RE.finditer(html):
        found.append(m.group(1))
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s*(?:\[at\]|\(at\)|&#64;)\s*", "@", text)
    for m in TEXT_EMAIL_RE.finditer(text):
        found.append(m.group(0))
    # 去掉 HTML 注释/脚本里的混淆噪音粗滤
    return found


def accept(email: str, site_host: str, mx_fn) -> tuple:
    """返回 (保留邮箱, 丢弃原因)。与 leads_clean 口径一致。"""
    email = email.strip().strip(".,;<>\"'").lower()
    if not EMAIL_RE.match(email):
        return "", "bad_format"
    local, _, domain = email.partition("@")
    if domain in PRIVATE_DOMAINS:
        return "", "private_mailbox"
    if not same_site(domain, site_host):
        return "", "foreign_domain"
    if not ROLE_LOCAL_RE.match(local) and NAME_LOCAL_RE.match(local):
        return "", "personal_name_mail"
    if not mx_fn(domain):
        return "", "mx_dead"
    return email, ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--cleaned-file", default="")
    args = ap.parse_args()

    src = Path(args.cleaned_file) if args.cleaned_file else (
        PROJECT / "content" / "leads" / "cleaned" / f"{args.date}.jsonl")
    if not src.exists():
        print(f"[mine] file not found: {src}", file=sys.stderr)
        sys.exit(1)

    targets = []
    with open(src, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if not rec.get("email") and rec.get("website"):
                targets.append(rec)
    print(f"[mine] targets (no email, has website): {len(targets)}")

    # 复用 leads_clean 的 MX 逻辑
    sys.path.insert(0, str(PROJECT / "pipeline"))
    from leads_clean import mx_alive  # noqa: E402

    stats = {"sites_visited": 0, "pages_fetched": 0, "sites_hit": 0,
             "emails_found": 0, "dropped": 0}
    drops: dict = {}
    out_rows = []

    for rec in targets:
        website = rec["website"].rstrip("/")
        host = urlparse(website).netloc
        got = None
        visited = False
        for path in COMMON_PATHS:
            url = website + path
            html = fetch(url)
            stats["pages_fetched"] += 1
            if not html:
                time.sleep(DELAY)
                continue
            visited = True
            cands = []
            seen = set()
            for e in extract_emails(html):
                kept, reason = accept(e, host, mx_alive)
                if kept and kept not in seen:
                    seen.add(kept)
                    cands.append(kept)
                elif reason:
                    drops[reason] = drops.get(reason, 0) + 1
                    stats["dropped"] += 1
            if cands:
                # 优先 info/enquiry 类职务前缀
                cands.sort(key=lambda e: 0 if ROLE_LOCAL_RE.match(e.split("@")[0]) else 1)
                got = (url, cands[0])
                break
            time.sleep(DELAY)
        if visited:
            stats["sites_visited"] += 1
        if got:
            stats["sites_hit"] += 1
            stats["emails_found"] += 1
            url, email = got
            out_rows.append({
                "company": rec.get("company", ""),
                "email": email,
                "source": "website_mining",
                "source_url": url,
                "website": rec.get("website", ""),
                "personalization_note": rec.get("personalization_note", ""),
            })
            print(f"  [hit] {rec.get('company','')} -> {email}  ({url})")
        else:
            print(f"  [miss] {rec.get('company','')} ({website})")
        time.sleep(DELAY)

    out_dir = PROJECT / "content" / "leads" / "cleaned"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{args.date}-mined.jsonl"
    with open(out_file, "w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("== 官网挖邮箱统计 ==")
    print(f"目标站数: {len(targets)}")
    print(f"pages_fetched: {stats['pages_fetched']}")
    print(f"sites_hit: {stats['sites_hit']}")
    print(f"emails_found: {stats['emails_found']}")
    print(f"dropped: {stats['dropped']}  by_reason: {json.dumps(drops, ensure_ascii=False)}")
    print(f"输出: {out_file}")


if __name__ == "__main__":
    main()
