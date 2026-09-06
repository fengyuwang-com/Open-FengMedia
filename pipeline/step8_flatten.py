#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia step8: 成品归集 → 根目录傻瓜文件夹平铺镜像。

规范见 docs/06-编程/06-傻瓜文件夹规范.md。
幂等：重复跑只覆盖同名文件。

双轨（2026-09 项目制并轨）:
  1) 旧轨: pipeline/output/{tid}/ 混放目录（有 meta.json 的老选题）
  2) 新轨: projects/<项目>/ 项目夹（有 文案.md 的项目制视频）
     final.mp4→videos/  cards/cover.jpg+bg→images/  文案.md→scripts/
     audio/voice.mp3→audio/  发布记录→published/

用法:
  python pipeline/step8_flatten.py                # 全量镜像（旧 tid + 所有 projects/ 成品项目）
  python pipeline/step8_flatten.py t003           # 只镜像一个旧 tid
  python pipeline/step8_flatten.py 2026-09-06_平台杀熟   # 只镜像一个项目夹
  python pipeline/step8_flatten.py --dry-run 2026-09-06_平台杀熟  # 只列出将归集的文件，不复制
"""
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
PROJECTS = BASE / "projects"

TARGETS = {
    "videos": BASE / "videos",
    "images": BASE / "images",
    "scripts": BASE / "scripts",
    "audio": BASE / "audio",
    "published": BASE / "published",
}


def safe_name(title: str, tid: str) -> str:
    t = re.sub(r'[\\/:*?"<>|\s]', "", title or "").strip()[:8]
    return t or tid


class Mirror:
    """复制器：--dry-run 时只数不清。"""

    def __init__(self, dry: bool):
        self.dry = dry
        self.n = 0
        self.plan = []

    def copy(self, src: Path, dest: Path):
        self.plan.append(f"{src.name} → {dest.relative_to(BASE)}")
        if not self.dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        self.n += 1

    def text(self, dest: Path, content: str):
        self.plan.append(f"(生成) → {dest.relative_to(BASE)}")
        if not self.dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")
        self.n += 1


def proj_title(p: Path, pid: str) -> str:
    f = p / "文案.md"
    if f.exists():
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("# "):
                return ln.strip()[2:].strip()
    return pid


def flatten_old(tid: str, dry: bool = False) -> bool:
    d = OUT / tid
    meta_f = d / "meta.json"
    if not meta_f.exists():
        return False
    m = Mirror(dry)
    meta = json.loads(meta_f.read_text(encoding="utf-8"))
    title = meta.get("title", tid)
    name = safe_name(title, tid)
    prefix = f"{tid}_{name}"

    # 1) 成品视频：只镜像一个（MPT 真实素材 > 分层版 > PPT 兜底）
    for cand in (d / "final_mpt.mp4", d / "final_hypeframes.mp4", d / "final.mp4"):
        if cand.exists():
            m.copy(cand, TARGETS["videos"] / f"{prefix}_final.mp4")
            break

    # 2) 图片：封面 + 信息卡
    if (d / "cover.jpg").exists():
        m.copy(d / "cover.jpg", TARGETS["images"] / f"{prefix}_cover.jpg")
    for img in sorted((d / "images").glob("*.jpg")) if (d / "images").exists() else []:
        m.copy(img, TARGETS["images"] / f"{prefix}_{img.name}")

    # 3) 文案
    if (d / "script.md").exists():
        m.copy(d / "script.md", TARGETS["scripts"] / f"{prefix}.md")

    # 4) 音频
    if (d / "voice.mp3").exists():
        m.copy(d / "voice.mp3", TARGETS["audio"] / f"{prefix}.mp3")

    # 5) 发布记录
    bvid = meta.get("bvid", "") or meta.get("bv", "")
    pub_at = meta.get("published_at", "") or meta.get("queued_at", "")
    stage = meta.get("stage", "")
    rec = (f"title: {title}\ntid: {tid}\nstage: {stage}\n"
           f"bvid: {bvid}\npublished_at: {pub_at}\n"
           f"video: videos/{prefix}_final.mp4\n"
           f"mirrored_at: {datetime.now().isoformat(timespec='seconds')}\n")
    m.text(TARGETS["published"] / f"{prefix}.txt", rec)

    _report(tid, m, dry)
    return True


def flatten_project(pid: str, dry: bool = False) -> bool:
    p = PROJECTS / pid
    if not (p / "文案.md").exists():
        return False
    m = Mirror(dry)
    title = proj_title(p, pid)
    prefix = f"{pid}_{safe_name(title, pid)}"

    # 1) 成品视频（MPT > 分层版 > PPT 兜底，与旧轨同优先级）
    final = next((c for c in (p / "final_mpt.mp4", p / "final_hypeframes.mp4",
                              p / "final.mp4") if c.exists()), None)
    if final:
        m.copy(final, TARGETS["videos"] / f"{prefix}_final.mp4")

    # 2) 图片：封面海报 + 段背景
    if (p / "cards" / "cover.jpg").exists():
        m.copy(p / "cards" / "cover.jpg", TARGETS["images"] / f"{prefix}_cover.jpg")
    for img in sorted((p / "cards").glob("bg_*.jpg")):
        m.copy(img, TARGETS["images"] / f"{prefix}_{img.name}")

    # 3) 文案
    m.copy(p / "文案.md", TARGETS["scripts"] / f"{prefix}.md")

    # 4) 音频（不改动产物本体，只复制）
    if (p / "audio" / "voice.mp3").exists():
        m.copy(p / "audio" / "voice.mp3", TARGETS["audio"] / f"{prefix}.mp3")

    # 5) 发布记录（项目夹无 meta.json，字段从文件推导）
    rec = (f"title: {title}\nproject: {pid}\nstage: ready_for_click\n"
           f"bvid: \npublished_at: \n"
           f"video: videos/{prefix}_final.mp4\n"
           f"mirrored_at: {datetime.now().isoformat(timespec='seconds')}\n")
    m.text(TARGETS["published"] / f"{prefix}.txt", rec)

    _report(pid, m, dry)
    return True


def _report(pid: str, m: Mirror, dry: bool):
    head = "[DRY] " if dry else "[OK] "
    print(f"{head}{pid} → {m.n} 个文件")
    for ln in m.plan:
        print(f"  {ln}")


def flatten_one(name: str, dry: bool = False) -> bool:
    """双轨分发：旧目录存在走旧逻辑，projects/ 存在走新逻辑，都有则旧轨优先。"""
    if (OUT / name / "meta.json").exists():
        return flatten_old(name, dry)
    if (PROJECTS / name / "文案.md").exists():
        return flatten_project(name, dry)
    print(f"[SKIP] {name}: 无 output/{name}/meta.json 也无 projects/{name}/文案.md")
    return False


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    if args:
        names = args
    else:
        names = sorted(p.name for p in OUT.glob("t*") if (p / "meta.json").exists())
        names += sorted(p.name for p in PROJECTS.glob("*")
                        if (p / "文案.md").exists() and (p / "final.mp4").exists())
    ok = sum(flatten_one(t, dry) for t in names)
    print(f"[DONE] 归集{'预演' if dry else '完成'}: {ok}/{len(names)} 个选题/项目")


if __name__ == "__main__":
    main()
