#!/usr/bin/env python3
"""词表×组合×正则 域名可注册性查询包装（基于 domain-check CLI）。

纯标准库；限速调用 domain-check，输出 available.csv / registered.csv。
"""
import argparse
import csv
import datetime
import json
import os
import shutil
import subprocess
import sys
import time

DEFAULT_TLDS = ["com", "ai"]


def build_patterns(words, prefix, suffix):
    """返回组合后的词根列表（prefix/suffix 拼在词前后）。"""
    out = []
    for w in words:
        out.append(f"{prefix}{w}{suffix}")
    return out


def main():
    p = argparse.ArgumentParser(description="domain-check 包装：词表组合查域名可注册性")
    p.add_argument("--words", nargs="+", required=True, help="词根列表，如 fengmedia getfeng")
    p.add_argument("--prefix", default="", help="每个词根前缀")
    p.add_argument("--suffix", default="", help="每个词根后缀")
    p.add_argument("--tlds", default=",".join(DEFAULT_TLDS), help="逗号分隔 TLD 列表")
    p.add_argument("--regex", default=None, help="正则，透传给 domain-check --pattern")
    p.add_argument("--limit", type=int, default=200, help="最多查询的组合数上限")
    p.add_argument("--out", default=".", help="CSV 输出目录")
    p.add_argument("--dry-run", action="store_true", help="只预览 domain-check 生成的组合，不查询")
    p.add_argument("--yes", action="store_true", help="跳过确认直接跑")
    p.add_argument("--batch-size", type=int, default=10, help="每批查询数，批间休息")
    p.add_argument("--batch-sleep", type=float, default=3.0, help="批间秒数（限速）")
    p.add_argument("--no-verify", action="store_true", help="跳过 available 二次复核（默认开启：rdap.org 复核，误报是真实发生过的事故）")
    args = p.parse_args()

    dc = shutil.which("domain-check")
    if not dc:
        sys.exit("错误：找不到 domain-check，请先 cargo install domain-check")

    tlds = [t.strip() for t in args.tlds.split(",") if t.strip()]
    words = build_patterns(args.words, args.prefix, args.suffix)

    # 组合总数预览
    total = len(words) * len(tlds)
    combos = [f"{w}.{t}" for w in words for t in tlds]
    print(f"词根 {len(words)} 个 x TLD {len(tlds)} 个 = {total} 个组合")
    print("前 10 个:", ", ".join(combos[:10]), "..." if total > 10 else "")
    if args.limit and total > args.limit:
        combos = combos[: args.limit]
        print(f"已达 --limit={args.limit}，截断为 {len(combos)} 个")
    if not combos:
        sys.exit("没有可查询的组合")

    if args.dry_run:
        cmd = [dc, "--dry-run", "-t", ",".join(tlds)] + words
        if args.prefix:
            cmd += ["--prefix", args.prefix]
        if args.suffix:
            cmd += ["--suffix", args.suffix]
        subprocess.run(cmd)
        return

    if not args.yes:
        ans = input(f"确认真跑 {len(combos)} 个查询？(y/N) ").strip().lower()
        if ans != "y":
            print("已取消（加 --yes 跳过确认）")
            return

    common = ["-t", ",".join(tlds), "--json"]
    if args.regex:
        common += ["--pattern", args.regex]

    results = []  # (domain, tld, available_bool)
    # 按批调用 domain-check，传整批词根，进程级退避
    for i in range(0, len(combos), args.batch_size):
        batch_words = sorted({c.rsplit(".", 1)[0] for c in combos[i : i + args.batch_size]})
        cmd = [dc] + common + batch_words
        print(f"[{i+1}/{len(combos)}] 查询 {len(batch_words)} 词根 x {len(tlds)} TLD ...")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        except subprocess.TimeoutExpired:
            print("  批超时，休息后继续")
            time.sleep(args.batch_sleep * 2)
            continue
        out = r.stdout.strip()
        if out:
            try:
                data = json.loads(out)
                entries = data if isinstance(data, list) else data.get("results", data.get("domains", [data]))
                for e in entries:
                    dom = e.get("domain") or e.get("name") or ""
                    avail = e.get("available")
                    if avail is None:
                        avail = e.get("is_available", False)
                    if not dom:
                        continue
                    tld = dom.rsplit(".", 1)[-1] if "." in dom else ""
                    results.append((dom, tld, bool(avail)))
            except json.JSONDecodeError:
                print("  JSON 解析失败，原始输出前 200 字：", out[:200])
        else:
            print("  无输出 stderr:", r.stderr.strip()[:200])
        if i + args.batch_size < len(combos):
            time.sleep(args.batch_sleep)

    os.makedirs(args.out, exist_ok=True)

    # 复核闸：available 一律二次确认（domain-check 偶发把超时/限流当"未注册"，
    # mediaos.com 误报事故 2026-09-12——不复核不许进 available.csv）
    verified, demoted, unverified = [], [], []
    if not args.no_verify:
        import socket
        import urllib.error
        import urllib.request
        av_list = [(d, t) for d, t, a in results if a]
        print(f"复核闸：逐个 RDAP/WHOIS 二次确认 {len(av_list)} 个 available ...")
        for dom, tld in av_list:
            ok = None  # None=无法判定
            try:
                urllib.request.urlopen(f"https://rdap.org/domain/{dom}", timeout=15)
                ok = False  # 200=已注册 → 误报
            except urllib.error.HTTPError as e:
                ok = True if e.code == 404 else None
            except Exception:
                ok = None
            if ok is None:  # rdap.org 不覆盖（如 .ai 403）→ whois 兜底
                try:
                    whois_host = "whois.nic.ai" if tld == "ai" else None
                    if whois_host:
                        s = socket.create_connection((whois_host, 43), timeout=15)
                        s.sendall((dom + "\r\n").encode())
                        data = b""
                        while True:
                            chunk = s.recv(4096)
                            if not chunk:
                                break
                            data += chunk
                        s.close()
                        txt = data.decode(errors="replace").lower()
                        ok = True if ("not found" in txt or "no match" in txt) else (False if "domain name" in txt else None)
                except Exception:
                    ok = None
            time.sleep(1.5)
            if ok is True:
                verified.append((dom, tld, True))
            elif ok is False:
                demoted.append((dom, tld))
                print(f"  误报降级：{dom} 实际已注册")
            else:
                unverified.append((dom, tld))
                print(f"  无法复核，单列：{dom}")
    else:
        verified = [(d, t, a) for d, t, a in results if a]
    reg_final = [(d, t, a) for d, t, a in results if not a] + [(d, t, False) for d, t in demoted]

    now = datetime.datetime.now().isoformat(timespec="seconds")
    files = {}
    for name, rows in (("available.csv", verified), ("registered.csv", reg_final), ("unverified.csv", [(d, t, None) for d, t in unverified])):
        path = os.path.join(args.out, name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["domain", "tld", "checked_at"])
            for dom, tld, _ in rows:
                w.writerow([dom, tld, now])
        if rows or name == "available.csv":
            files[name] = path
    av = len(verified)
    print(f"完成：共 {len(results)} 条，available(复核后) {av} / registered {len(reg_final)}"
          + (f" / unverified {len(unverified)}" if unverified else ""))
    for n, pth in files.items():
        print(f"  {n}: {pth}")


if __name__ == "__main__":
    main()
