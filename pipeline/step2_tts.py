#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线全自动流水线 — 阶段2：脚本→语音 (Edge-TTS)

输入: pipeline/output/<tid>/script.md 里的 TTS 文本（或 meta 驱动）
输出: pipeline/output/<tid>/voice.mp3 + voice_segments.json
"""
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

import edge_tts

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
VOICE = "zh-CN-XiaoxiaoNeural"   # 晓晓（用户拍板的临时默认, 可随时换）
RATE = "+8%"                     # 稍快, 口播感
FALLBACK_VOICE = "zh-CN-YunxiNeural"


async def synth(text: str, out_file: Path, voice: str = VOICE):
    await edge_tts.Communicate(text, voice, rate=RATE).save(str(out_file))


def split_for_tts(tts_text: str, max_len: int = 400) -> list[str]:
    """Edge-TTS 单次合成有长度限制, 按句号切段。"""
    import re
    sents = re.split(r"(?<=[。！？!?])", tts_text)
    chunks, buf = [], ""
    for s in sents:
        if len(buf) + len(s) > max_len and buf:
            chunks.append(buf.strip())
            buf = s
        else:
            buf += s
    if buf.strip():
        chunks.append(buf.strip())
    return [c for c in chunks if c]


async def run(tid: str, text_override: str | None = None):
    d = OUT / tid
    script = d / "script.md"
    if not script.exists() and not text_override:
        print(f"[ERR] {script} 不存在。先跑 step1_script.py")
        sys.exit(1)

    if text_override:
        tts_text = text_override
    else:
        # 从 script.md 抽正文做口播稿：去掉标题/引用/标记行
        lines = script.read_text(encoding="utf-8").splitlines()
        keep = []
        skip_prefixes = ("#", ">", "-", "```", "|")
        for ln in lines:
            s = ln.strip()
            if not s or any(s.startswith(p) for p in skip_prefixes):
                continue
            keep.append(s)
        tts_text = "".join(keep) if keep else ""

    if not tts_text:
        print("[ERR] 口播文本为空")
        sys.exit(1)

    chunks = split_for_tts(tts_text)
    print(f"[TTS] {len(chunks)} 段, 共 {len(tts_text)} 字, 音色 {VOICE}")

    segs = []
    merged_ok = True
    for i, chunk in enumerate(chunks):
        seg_file = d / f"_seg{i}.mp3"
        try:
            await synth(chunk, seg_file)
        except Exception as e:
            print(f"[WARN] 段{i} 失败({e}), 用备用音色重试")
            try:
                await synth(chunk, seg_file, FALLBACK_VOICE)
            except Exception as e2:
                print(f"[FAIL] 段{i} 彻底失败: {e2}")
                merged_ok = False
                continue
        segs.append(seg_file.name)

    # 合并 mp3（直接二进制拼接 mp3 帧通常可播; 更稳的做法后续换 ffmpeg concat）
    final = d / "voice.mp3"
    with open(final, "wb") as w:
        for name in segs:
            w.write((d / name).read_bytes())
    for name in segs:
        (d / name).unlink()

    (d / "tts_meta.json").write_text(
        json.dumps({
            "voice": VOICE,
            "rate": RATE,
            "segments": len(segs),
            "chars": len(tts_text),
            "ok": merged_ok,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] 语音已生成: {final} ({final.stat().st_size//1024} KB)")


if __name__ == "__main__":
    tid = sys.argv[1]
    override = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else None
    asyncio.run(run(tid, override))
