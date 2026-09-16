# -*- coding: utf-8 -*-
"""SoHigh D5 质检层：Route 检查器。

对文本按指定 Route（content/routes.yaml 定义）做机器可验的启发式检查：
  a) 钩子区（前 60 字 ≈ 前 3 秒）：数字 / 反焦虑否定词 / 身份反差 / 悬念词等
     特征（特征词表来自 routes.yaml 各卡的 hook_markers 字段），命中 >=1 即钩子过；
  b) 禁用语：命中该 Route banned 词表任一 → route_pass=False；
  c) 句例特征：phrases 命中度（软信号，只记不否决）。

CLI:
  python pipeline/route_checker.py <文件路径或文本路径> --route r1_money
输出 JSON（stdout，UTF-8）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ROUTES_YAML = PROJECT_ROOT / "content" / "routes.yaml"

# 钩子区长度（≈ 口播前 3 秒 / 前 60 字）
HOOK_ZONE_LEN = 60

# 通用信号词表（与 Route 无关的四大类，供 signals 展示）
GENERIC = {
    "has_digit": re.compile(r"[0-9０-９]|[一二两三四五六七八九十百千万亿]+[块钱元月年wW万]"),
    "anti_anxiety": re.compile(r"不聊|不晒|不吹|不制造焦虑|别再|先泼|泼冷水|说实话|真相是|其实不"),
    "identity_contrast": re.compile(
        r"00后|90后|95后|双非|二本|专科|小镇|普通人|小白|素人|外行|宝妈|中学生|大专"
        r"|非科班|文科生|转行|逆袭|从.*?到.*( 月入|年入|还清|到账)"
    ),
    "suspense": re.compile(r"结果|没想到|后来|反转|秘密|内幕|背后|真相|为什么|凭什么|直到|竟然|居然"),
}


def load_routes():
    with open(ROUTES_YAML, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {r["id"]: r for r in data["routes"]}


def clean_text(text):
    """去掉 article.md 的元数据行（@作者、![图片]、链接行），保留标题与正文。"""
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("@") or s.startswith("![") or s.startswith("[!") :
            continue
        if re.match(r"^\[?[Xx] 原文", s) or "x.com/" in s and len(s) < 200:
            continue
        lines.append(s)
    # 去掉 markdown 标记，压成一段
    joined = "\n".join(lines)
    joined = re.sub(r"^#+\s*", "", joined, flags=re.M)
    joined = re.sub(r"[*_`>#\[\]()!]", "", joined)
    joined = re.sub(r"\s+", "", joined)  # 中文场景去空白便于按字数截断
    return joined


def check(text, route_id, routes=None):
    """检查 text 是否符合 route_id 的钩子/禁用语特征。

    返回 {"route_pass": bool, "signals": {...}}。
    route_pass=False 当且仅当命中禁用语；钩子与 phrases 均为信号记录。
    """
    routes = routes or load_routes()
    if route_id not in routes:
        raise ValueError(f"未知 Route: {route_id}（可选: {sorted(routes)}）")
    route = routes[route_id]

    cleaned = clean_text(text)
    hook_zone = cleaned[:HOOK_ZONE_LEN]

    # a) 钩子特征：通用四类 + 该 Route 的 hook_markers（正则片段列表）
    generic_hits = {k: bool(p.search(hook_zone)) for k, p in GENERIC.items()}
    marker_hits = []
    for marker in route.get("hook_markers") or []:
        if re.search(marker, hook_zone):
            marker_hits.append(marker)
    hook_pass = any(generic_hits.values()) or len(marker_hits) > 0

    # b) 禁用语（全文扫描，硬否决）
    banned_hits = [w for w in route.get("banned") or [] if w and w.lower() in cleaned.lower()]

    # c) phrases 命中度（软信号）
    phrase_hits = {p: cleaned.count(p) for p in route.get("phrases") or [] if cleaned.count(p) > 0}

    route_pass = len(banned_hits) == 0
    return {
        "route_pass": route_pass,
        "signals": {
            "route_id": route_id,
            "hook_zone": hook_zone,
            "hook_pass": hook_pass,
            "generic_hits": generic_hits,
            "hook_marker_hits": marker_hits,
            "banned_hits": banned_hits,
            "phrase_hits": phrase_hits,
        },
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Route 检查器（SoHigh D5）")
    ap.add_argument("source", help="待检查文本文件路径")
    ap.add_argument("--route", required=True, help="Route id，如 r1_money")
    ap.add_argument("--raw", action="store_true", help="把 source 当作文本本身而非文件路径")
    args = ap.parse_args()

    if args.raw:
        text = args.source
    else:
        text = Path(args.source).read_text(encoding="utf-8")
    result = check(text, args.route)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
