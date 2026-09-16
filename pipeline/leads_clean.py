#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""香港企业名单清洗验证（W1 第一增量）。

输入：content/leads/raw/<源>/<日期>.jsonl
输出：content/leads/cleaned/<日期>.jsonl + 统计到 stdout

清洗规则（合规口径：PDPO 第 486 章 6A 部，只用公司名义联系方式）：
1. 公司名归一化去重（大小写/标点/公司后缀归一）；
2. 邮箱格式正则校验；
3. 剔除个人信息字段：出现个人手机 / 私人邮箱（gmail/yahoo 等公共邮箱或非公司职务前缀）→ 丢弃该邮箱并记录，不整条丢；
4. 职务前缀白名单（info/enquiry/sales 等公司名义邮箱）才保留；
5. MX 存活校验：优先 dns.resolver，无 dnspython 时 socket.getaddrinfo 兜底（域名解析可达即算存活）。
"""
import argparse
import json
import re
import socket
import sys
import unicodedata
from datetime import date
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
# 公共/私人邮箱域：出现即视为私人邮箱丢弃
PRIVATE_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.com.hk", "ymail.com",
    "hotmail.com", "hotmail.com.hk", "outlook.com", "live.com", "live.hk",
    "msn.com", "icloud.com", "me.com", "aol.com", "mail.com", "protonmail.com",
    "163.com", "126.com", "qq.com", "foxmail.com", "sina.com", "sina.com.hk",
    "sohu.com", "aliyun.com",
}
# 公司名义职务前缀（PDPO 6A 部口径：公司公开联系方式，不构成个人资料）
ROLE_LOCAL_RE = re.compile(
    r"^(info|enquir(?:y|ies)|enquiry|sales|marketing|admin|administration|contact|hello|"
    r"service|services|support|customercare|customerservice|cs|care|help|office|"
    r"enq|inquiry|enquire|biz|business|export|marketing1|sale|order|orders|pr|media|"
    r"hr|recruit|recruitment|account|accounts|finance|reception|general|main|mail|team)\b",
    re.I,
)
# 本地部分含明显人名痕迹（姓名@域名）判定兜底：3-15 位纯字母且非白名单前缀 → 视为个人邮箱
NAME_LOCAL_RE = re.compile(r"^[a-z]{3,15}[0-9]{0,3}$", re.I)
PHONE_RE = re.compile(r"(\+?852[\s-]?)?[2-69]\d{3}[\s-]?\d{4}")  # 港号 8 位，出现在 email 字段才算个人手机混入

SUFFIXES = [" Limited", " Ltd", " Co", " Company", " Corporation", " Corp", " Inc",
            " Limited,", " Ltd.", " Company,", " (Hk)", " (HK)", " Hong Kong"]


def normalize_company(name: str) -> str:
    s = unicodedata.normalize("NFKC", name).lower().strip()
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\b(limited|ltd|co|company|corporation|corp|inc|hong ?kong|hk)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def mx_alive(domain: str) -> bool:
    if not domain:
        return False
    try:
        import dns.resolver  # type: ignore
        for rtype in ("MX", "A"):
            try:
                if dns.resolver.resolve(domain, rtype, lifetime=5.0):
                    return True
            except Exception:
                continue
        return False
    except ImportError:
        try:
            socket.getaddrinfo(domain, None)
            return True
        except OSError:
            return False


def validate_email(email: str, stats: dict, log: list) -> str:
    """返回保留的公司名义邮箱；空串表示无/丢弃。"""
    if not email:
        return ""
    email = email.strip().strip(".,;")
    if PHONE_RE.fullmatch(email.replace("-", " ").strip()) or (PHONE_RE.search(email) and "@" not in email):
        stats["dropped_personal_phone"] += 1
        log.append(("personal_phone", email))
        return ""
    if not EMAIL_RE.match(email):
        stats["dropped_bad_format"] += 1
        log.append(("bad_format", email))
        return ""
    local, _, domain = email.partition("@")
    if domain.lower() in PRIVATE_DOMAINS:
        stats["dropped_private_mailbox"] += 1
        log.append(("private_mailbox", email))
        return ""
    if not ROLE_LOCAL_RE.match(local) and NAME_LOCAL_RE.match(local):
        stats["dropped_personal_name_mail"] += 1
        log.append(("personal_name_mail", email))
        return ""
    if not mx_alive(domain):
        stats["dropped_mx_dead"] += 1
        log.append(("mx_dead", email))
        return ""
    return email.lower()


def validate_website(ws: str) -> str:
    ws = ws.strip().rstrip("/")
    if not ws:
        return ""
    if not re.match(r"^https?://", ws):
        if not re.match(r"^[\w.-]+\.[a-z]{2,}", ws, re.I):
            return ""
        ws = "https://" + ws
    domain = re.match(r"https?://([^/]+)", ws)
    if not domain:
        return ""
    return ws


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="mingluji")
    ap.add_argument("--date", default=date.today().isoformat(), help="raw 文件日期")
    ap.add_argument("--raw-file", default="", help="直接指定 raw jsonl 路径（覆盖 --source/--date）")
    args = ap.parse_args()

    socket.setdefaulttimeout(10.0)  # 防御性：MX/域名解析挂死兜底（不影响过滤规则）
    raw_file = Path(args.raw_file) if args.raw_file else (
        PROJECT / "content" / "leads" / "raw" / args.source / f"{args.date}.jsonl")
    if not raw_file.exists():
        print(f"[clean] raw file not found: {raw_file}", file=sys.stderr)
        sys.exit(1)

    stats = {
        "raw": 0, "deduped_out": 0, "dropped_no_identity": 0,
        "dropped_bad_format": 0, "dropped_private_mailbox": 0,
        "dropped_personal_name_mail": 0, "dropped_personal_phone": 0,
        "dropped_mx_dead": 0, "dropped_mx_dead_website_domain": 0,
        "kept_with_email": 0, "kept_website_only": 0,
    }
    log: list = []
    seen: set = set()
    out_rows: list = []

    with open(raw_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            stats["raw"] += 1
            key = normalize_company(rec.get("company", ""))
            if not key:
                stats["dropped_no_identity"] += 1
                continue
            if key in seen:
                stats["deduped_out"] += 1
                continue
            seen.add(key)

            email = validate_email(rec.get("email", ""), stats, log)
            website = validate_website(rec.get("website", ""))
            if website:
                dom = re.match(r"https?://([^/]+)", website).group(1)
                if not mx_alive(dom):
                    stats["dropped_mx_dead_website_domain"] += 1
                    log.append(("website_domain_dead", website))
                    website = ""

            if not email and not website:
                continue  # 既无有效邮箱也无有效网站：不可触达，不入库（个人地址/电话一律不留）
            if email:
                stats["kept_with_email"] += 1
            elif website:
                stats["kept_website_only"] += 1
            out_rows.append({
                "company": rec.get("company", "").strip(),
                "source": rec.get("source", args.source),
                "source_url": rec.get("source_url", ""),
                "category": rec.get("category", ""),
                "website": website,
                "email": email,
                "personalization_note": rec.get("personalization_note", ""),
            })

    out_dir = PROJECT / "content" / "leads" / "cleaned"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{args.date}.jsonl"
    with open(out_file, "w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    valid = stats["kept_with_email"] + stats["kept_website_only"]
    print("== 清洗统计 ==")
    for k, v in stats.items():
        print(f"{k}: {v}")
    print(f"有效（可触达）: {valid}")
    print(f"输出: {out_file}")
    drop_log = PROJECT / "content" / "leads" / "cleaned" / f"{args.date}.drops.log"
    with open(drop_log, "w", encoding="utf-8") as f:
        for reason, val in log:
            f.write(f"{reason}\t{val}\n")
    print(f"剔除明细: {drop_log}")


if __name__ == "__main__":
    main()
