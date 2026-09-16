#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tid ↔ BV 映射解析（step6/step7 共用小函数）。

唯一可靠通道：content/queue/README.md 表格行的 `A-(t\\d+)` 标记
（step4_queue 登记时写入，与 pipeline/output/<tid>/meta.json 的 id 同源）。
规范依据：docs/09-开源生态/08-E路遗留项抽查.md §E（弃用来源1，宁缺毋错）。
"""
import re
from pathlib import Path

BV_RE = re.compile(r"BV[a-zA-Z0-9]{10}")
TID_RE = re.compile(r"A-(t\d+)")


def parse_queue_tid_bv_map(queue_readme: Path) -> dict[str, str]:
    """从 queue README 表格解析 tid → BV号 映射。

    只认 `A-t<数字>` 标记且同行含 BV 号的表格行；映射不上的 tid 不出现在
    结果里（调用方留空占位，绝不轮配——宁缺毋错）。
    """
    mapping: dict[str, str] = {}
    p = Path(queue_readme)
    if not p.exists():
        return mapping
    for line in p.read_text(encoding="utf-8").splitlines():
        if "|" not in line:
            continue
        cells = [c.strip() for c in line.split("|") if c.strip()]
        if len(cells) < 3:
            continue
        bv_match = BV_RE.search(line)
        tid_match = TID_RE.search(cells[0])
        if bv_match and tid_match:
            mapping[tid_match.group(1)] = bv_match.group(0)
    return mapping
