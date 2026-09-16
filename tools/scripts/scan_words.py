#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字幕/文案敏感词与口头禅规则扫描（词库 diff，零模型）:
  python scan_words.py <文案.md|*.srt|目录>
规则表在本文件顶部，按需增删。命中即报，不判断语义。
"""
import re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BAN = ["最强", "第一品牌", "国家", "国家级", "最高级", "顶级", "百分百", "稳赚", "保本",
       "绝无仅有", "史上最", "全网第一", "秒杀全网", "必赚"]          # 广告法极限词
RISK = ["内幕", "荐股", "带你买", "翻倍", "梭哈", "加杠杆", "借钱"]      # 财经风险词
FILLER = ["然后然后", "就是说就是说", "额", "嗯嗯嗯"]                    # 口头禅

def scan(p):
    t = Path(p).read_text(encoding="utf-8", errors="replace")
    hits = []
    for line_no, line in enumerate(t.splitlines(), 1):
        for w in BAN:
            if w in line: hits.append(f"{p}:{line_no} [广告法] {w}")
        for w in RISK:
            if w in line: hits.append(f"{p}:{line_no} [风险] {w}")
        for w in FILLER:
            if w in line: hits.append(f"{p}:{line_no} [口头禅] {w}")
    return hits

args = sys.argv[1:]
files = []
for a in args:
    p = Path(a)
    files += sorted(p.rglob("*.md")) + sorted(p.rglob("*.srt")) if p.is_dir() else [p]
allh = []
for f in files:
    try: allh += scan(f)
    except Exception as e: print(f"[SKIP] {f}: {e}")
print("\n".join(allh) if allh else "[OK] 未命中任何规则词")
print(f"--- 共 {len(allh)} 处，{len(files)} 个文件 ---")
