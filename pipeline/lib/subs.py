#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字幕公共库：清洗 + 智能断句。step3/step3b 共用，修"字幕怪怪"。"""
import re

# emoji / 符号区 / 控制符：ffmpeg 烧录会变豆腐块，TTS 会乱读，一律去掉
_STRIP_RE = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿⬀-⯿�\u200b\u200c\u200d\ufeff"
    "\u0000-\u0008\u000b\u000c\u000e-\u001f]",
)

# 主断句标点
_MAJOR = "。！？.!?；;\n"
# 长句二次切分标点
_MINOR = "，,：:、—…·「」『』（）()"


def clean_text(t: str) -> str:
    t = _STRIP_RE.sub("", t)
    # 多余空白压成一个，首尾去空格
    t = re.sub(r"\s+", "", t)
    return t.strip()


def split_smart(text: str, max_len: int = 22) -> list[str]:
    """先按主标点断句，超长句再按次标点切，每条 ≤ max_len 字。"""
    text = clean_text(text)
    if not text:
        return []
    sents, buf = [], ""
    for ch in text:
        buf += ch
        if ch in _MAJOR:
            if buf.strip():
                sents.append(buf.strip())
            buf = ""
    if buf.strip():
        sents.append(buf.strip())
    out = []
    for s in sents:
        while len(s) > max_len:
            cut = -1
            for i in range(max_len, max(0, max_len - 8), -1):
                if s[i] in _MINOR:
                    cut = i + 1
                    break
            if cut <= 0:
                cut = max_len
            out.append(s[:cut])
            s = s[cut:]
        if s:
            out.append(s)
    return out


def to_srt(chunks: list[str], total_chars: int, duration_s: float,
           max_dur: float = 4.0) -> str:
    """按字数比例分配时间，单条封顶 max_dur 秒。"""
    lines, t = [], 0.0
    for i, c in enumerate(chunks, 1):
        dur = min(max_dur, max(1.2, duration_s * len(c) / max(1, total_chars)))
        end = min(duration_s, t + dur)
        ts = lambda x: f"{int(x//3600):02}:{int(x%3600//60):02}:{x%60:06.3f}".replace(".", ",")
        lines.append(f"{i}\n{ts(t)} --> {ts(end)}\n{c}\n")
        t = end
    return "\n".join(lines)
