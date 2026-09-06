#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A线流水线 — 口型时间轴生成器 (v2 形象版组件)

Edge-TTS WordBoundary 字级时间戳 + pypinyin 韵母 → VRM blendshape 口型表
输出: pipeline/output/<tid>/visemes.json
格式: [{"t": 秒, "d": 时长秒, "shape": "aa|ee|ih|oh|ou|sil"}, ...]
"""
import asyncio
import json
import sys
from pathlib import Path

import edge_tts
from pypinyin import pinyin, Style

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"

# 拼音韵母 → VRM 标准口型 (A/I/U/E/O)
FINAL_MAP = {
    "a": "aa", "ia": "aa", "ua": "aa", "ang": "aa", "iang": "aa", "uang": "aa",
    "ai": "aa", "uai": "aa", "an": "aa", "uan": "aa", "ao": "oh", "iao": "oh",
    "i": "ih", "in": "ih", "ing": "ih", "ian": "ih", "iang2": "ih",
    "e": "ee", "ei": "ee", "en": "ee", "eng": "ee", "ie": "ee", "ue": "ee",
    "ve": "ee", "er": "ee",
    "u": "ou", "un": "ou", "ong": "ou", "iong": "ou",
    "o": "oh", "ou": "oh", "uo": "oh", "ui": "ou",
}


def text_to_shapes(text: str):
    """把文本逐字转口型序列（含标点=sil）。"""
    shapes = []
    for ch in text:
        if ch.isascii() and ch.isalnum():
            shapes.append("ih")
        elif "一" <= ch <= "鿿":
            py = pinyin(ch, style=Style.FINALS, strict=False)
            fin = py[0][0] if py and py[0] else ""
            shapes.append(FINAL_MAP.get(fin, "ee"))
        else:
            shapes.append("sil")
    return shapes


async def gen(tid: str, voice: str = "zh-CN-XiaoxiaoNeural"):
    d = OUT / tid
    script = d / "script.md"
    if not script.exists():
        print(f"[ERR] {script} 不存在")
        sys.exit(1)

    lines = script.read_text(encoding="utf-8").splitlines()
    body = [ln.strip() for ln in lines
            if ln.strip() and not ln.strip().startswith(("#", ">", "-", "|", "`"))]
    text = "".join(body)

    visemes = []
    comm = edge_tts.Communicate(text, voice, rate="+8%", boundary="WordBoundary")
    chars_done = 0  # WordBoundary 按词回调, 用累计字数对齐
    audio_ok = False
    with open(d / "voice_v2.mp3", "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
                audio_ok = True
            elif chunk["type"] == "WordBoundary":
                wtext = chunk["text"]
                dur = chunk["duration"] / 1e7
                t0 = chunk["offset"] / 1e7
                shapes = text_to_shapes(wtext)
                n = max(1, len(shapes))
                per = dur / n
                for i, s in enumerate(shapes):
                    visemes.append({"t": round(t0 + i * per, 3), "d": round(per, 3), "shape": s})

    if not audio_ok:
        print("[FAIL] 无音频数据")
        sys.exit(1)

    (d / "visemes.json").write_text(
        json.dumps({"voice": voice, "visemes": visemes}, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] visemes.json: {len(visemes)} 口型帧, 音频 voice_v2.mp3")


if __name__ == "__main__":
    tid = sys.argv[1] if len(sys.argv) > 1 else "t006"
    asyncio.run(gen(tid))
