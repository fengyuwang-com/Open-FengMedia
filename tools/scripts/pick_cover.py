#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视频帧自动选封面（OpenCV 帧差+清晰度评分，零模型）:
取信息量最高的帧做封面候选，输出 3 张。
用法: python pick_cover.py <video.mp4> [--out outdir]
"""
import argparse, sys
from pathlib import Path
import cv2
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ap = argparse.ArgumentParser()
ap.add_argument("video"); ap.add_argument("--out", default=None)
ap.add_argument("--n", type=int, default=3)
a = ap.parse_args()
out = Path(a.out or Path(a.video).parent / "cover_candidates"); out.mkdir(parents=True, exist_ok=True)

cap = cv2.VideoCapture(a.video)
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
cands = []
for i in range(0, n, max(1, n // 120)):
    cap.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, f = cap.read()
    if not ok:
        continue
    gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()          # 清晰度
    info = gray.std()                                       # 信息量（避免黑屏/纯色）
    cands.append((sharp * 0.6 + info * 0.4, i, f))
cands.sort(key=lambda x: -x[0])
for rank, (s, i, f) in enumerate(cands[:a.n], 1):
    p = out / f"cover_{rank}_f{i}.jpg"
    cv2.imwrite(str(p), f, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"[OK] {p} score={s:.0f}")
