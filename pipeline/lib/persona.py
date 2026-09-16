#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""人设库：读 Persona MD + 人设边界拦截（docs/01-人设/04-人设边界.md）。"""
import re
from pathlib import Path

# 六条红线（04-人设边界.md）→ 文本模式
RED_LINES = [
    ("预测股价", r"(股价|大盘|指数).{0,8}(会|将|必|肯定).{0,8}(涨|跌|破|到\d)"),
    ("荐股", r"(买入|卖出|加仓|减仓|抄底|清仓|重仓|全仓|梭哈|代码\d{6}|股票\d{6})"),
    ("攻击个人", r"(傻逼|脑残|去死|人渣|畜生|.*(滚出|封杀某某))"),
    ("碰政治", r"(政府倒台|颠覆|上街|游行|领导人(下台|死))"),
    ("散播恐慌", r"(马上崩盘|世界末日|所有人都会死|赶紧跑|一分不剩)"),
    ("保证赚钱", r"(保证赚|稳赚|包赚|零风险|100%收益|年化.{0,4}保底)"),
]

TITLE_SENSITIVE = ["套现", "收割", "造假", "欺诈", "爆雷", "跑路"]


# persona 文件可声明的元数据字段（key: value 行，与 ## 小节标题区分开）
META_KEYS = ("mode", "viewpoint_alignment", "fengyu_view_ref")


def load_persona(path: str | Path) -> dict:
    """读 Persona MD，按 ## 分节提炼：语气/钩子库/口头禅/节奏/结尾库/禁用。
    另解析元数据行 `mode: divergent` / `viewpoint_alignment: ...` / `fengyu_view_ref: ...`。"""
    text = Path(path).read_text(encoding="utf-8")
    persona = {"name": Path(path).stem, "voice": "", "hooks": [],
               "fillers": [], "outros": [], "banned": [], "rhythm": "",
               "mode": "", "viewpoint_alignment": "", "fengyu_view_ref": ""}
    cur = ""
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("## "):
            h = s[3:]
            cur = ("hooks" if "钩子" in h else "fillers" if "口头禅" in h
                   else "outros" if "结尾" in h else "banned" if "禁用" in h
                   else "rhythm" if "节奏" in h else "voice" if "语气" in h else "")
            continue
        if cur in ("hooks", "fillers", "outros", "banned") and s.startswith("- "):
            persona[cur].append(s[2:].strip())
        elif cur in ("voice", "rhythm") and s and not s.startswith(">"):
            persona[cur] += s
        elif not s.startswith(("#", ">", "-")):
            for k in META_KEYS:
                if s.startswith(f"{k}:") and not persona.get(k):
                    persona[k] = s.split(":", 1)[1].strip()
    return persona


def check_boundary(text: str, title: str = "") -> list[str]:
    """返回命中的红线名。空 = 通过。"""
    hits = []
    blob = f"{title}\n{text}"
    for name, pat in RED_LINES:
        if re.search(pat, blob):
            hits.append(name)
    if any(k in title for k in TITLE_SENSITIVE):
        hits.append("标题敏感词")
    return hits


def apply_flavor(text: str, persona: dict, slot: str = "hook") -> str:
    """把 XXXX 占位换成话题（调用方先换好），这里只做禁用词自检。"""
    for b in persona.get("banned", []):
        if b and b in text:
            text = text.replace(b, "")
    return text.strip()
