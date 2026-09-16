#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# projects 归档清理：删除 qa/ 临时帧与中间图（可重生成物），保留 final/文案/meta
import sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = Path(__file__).resolve().parents[2] / "projects"
KEEP = {"final.mp4", "文案.md", "meta.json", "segments.json", "subs.srt"}
freed = 0
count = 0
for proj in sorted(BASE.glob("*/")) if BASE.exists() else []:
    for p in list(proj.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(proj).as_posix()
        if rel.startswith("qa/") or (rel not in KEEP and p.suffix in {".png", ".jpg"} and "poster" not in rel.lower() and "cover" not in rel.lower()):
            freed += p.stat().st_size
            count += 1
            p.unlink()
print(f"[OK] 清理 {count} 个文件 {freed/1e6:.1f} MB 临时产物（qa帧/中间图）")
