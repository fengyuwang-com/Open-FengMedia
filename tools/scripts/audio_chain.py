#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""音频工程链（纯 ffmpeg，零模型）:
  loudnorm 响度标准化(-14 LUFS) / BGM 闪避(人声侧链) / 片头片尾拼接
用法:
  python audio_chain.py normalize <in.mp4|wav> <out>
  python audio_chain.py duck <voice> <bgm> <out>      # BGM 自动让位人声
  python audio_chain.py concat <head.mp4> <body.mp4> <tail.mp4> <out.mp4>
"""
import subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def run(c):
    r = subprocess.run(c, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stderr[-800:])
    print("[OK]", c[-1] if isinstance(c[-1], str) else c)

if sys.argv[1] == "normalize":   # 响度统一到 -14 LUFS（平台标准）
    run(["ffmpeg", "-y", "-v", "error", "-i", sys.argv[2],
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", sys.argv[3]])
elif sys.argv[1] == "duck":      # BGM 按人声自动压低 12dB
    run(["ffmpeg", "-y", "-v", "error", "-i", sys.argv[2], "-i", sys.argv[3],
         "-filter_complex",
         "[1:a]volume=0.4[bg];[bg][0:a]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[duck];"
         "[0:a][duck]amix=inputs=2:normalize=0",
         "-c:a", "aac", sys.argv[4]])
elif sys.argv[1] == "concat":
    import tempfile, os
    lst = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    for f in sys.argv[2:5]:
        lst.write(f"file '{f}'\n")
    lst.close()
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", lst.name, "-c", "copy", sys.argv[5]])
    os.unlink(lst.name)
