#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia step3c: MPT 真实素材渲染（替代 PPT 路线）。

输入: pipeline/output/<tid>/script.md + images/*.jpg
过程: 图拷进 MPT 沙箱 storage/local_videos/ → POST :8080/api/v1/videos
      (video_source=local, 晓晓配音, 16:9横屏, 字幕先关) → 轮询 → 拉回 mp4
输出: pipeline/output/<tid>/final_mpt.mp4（step8 优先镜像它）

MPT 本体在仓库外 ~/MoneyPrinterTurbo（MIT，隔离部署），
本脚本只走 HTTP API。MPT 没启动时报错并给启动命令。
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
MPT = "http://127.0.0.1:8080"


def _locate_mpt_local() -> Path:
    """自动定位 MPT 沙箱目录（去硬编码）：环境变量 > 并列目录 > D盘 > C盘。"""
    import os
    env = os.environ.get("MPT_LOCAL_DIR", "").strip()
    if env:
        return Path(env)
    for c in (BASE.parent / "MoneyPrinterTurbo" / "storage" / "local_videos",
              Path("~/MoneyPrinterTurbo/storage/local_videos"),
              Path(r"~/MoneyPrinterTurbo/storage/local_videos")):
        if c.exists() or c.parent.parent.exists():
            return c
    return Path("~/MoneyPrinterTurbo/storage/local_videos")


MPT_LOCAL = _locate_mpt_local()
VOICE = "zh-CN-XiaoxiaoNeural-Female"


def api(method: str, path: str, body: dict | None = None, timeout=30):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(MPT + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def tts_text_of(script_md: str) -> str:
    keep = []
    for ln in script_md.splitlines():
        s = ln.strip()
        if not s or s.startswith(("#", ">", "-", "```", "|")):
            continue
        keep.append(s)
    return "".join(keep)


def main(tid: str):
    d = OUT / tid
    script_f = d / "script.md"
    if not script_f.exists():
        print("[ERR] 无 script.md，先跑 step1_script.py")
        sys.exit(1)
    imgs = sorted((d / "images").glob("*.jpg")) if (d / "images").exists() else []
    if not imgs:
        print("[ERR] images/ 为空，先跑 step1b_images.py 再渲染")
        sys.exit(1)

    try:
        api("GET", "/ping", timeout=5)
    except Exception:
        print("[ERR] MPT 服务没在跑。先启动：")
        print(f"  cd {MPT_LOCAL.parent.parent}; .venv\\Scripts\\python.exe main.py")
        sys.exit(2)

    # 1) 图进沙箱
    MPT_LOCAL.mkdir(parents=True, exist_ok=True)
    mats = []
    for i, img in enumerate(imgs[:8]):
        dest = MPT_LOCAL / f"{tid}_{i}.jpg"
        dest.write_bytes(img.read_bytes())
        mats.append({"provider": "local", "url": dest.name})

    # 2) 下单
    text = tts_text_of(script_f.read_text(encoding="utf-8"))
    resp = api("POST", "/api/v1/videos", {
        "video_subject": tid,
        "video_script": text[:1500],
        "video_source": "local",
        "video_materials": mats,
        "video_aspect": "16:9",
        "video_count": 1,
        "voice_name": VOICE,
        "subtitle_enabled": False,
        "bgm_type": "none",
    }, timeout=60)
    task_id = resp["data"]["task_id"]
    print(f"[..] MPT 任务 {task_id}，轮询中…")

    # 3) 轮询（最长 15 分钟）
    final_rel = ""
    for _ in range(45):
        time.sleep(20)
        st = api("GET", f"/api/v1/tasks/{task_id}", timeout=20)["data"]
        if st.get("error"):
            print(f"[FAIL] MPT {st.get('failed_stage')}: {st['error']}")
            sys.exit(3)
        if st.get("state") == 1 and st.get("videos"):
            final_rel = st["videos"][0].lstrip("/")
            break
        print(f"  .. {st.get('progress')}%")

    if not final_rel:
        print("[FAIL] MPT 超时未出片")
        sys.exit(3)

    # 4) 拉回 FengMedia（stream 路径不含 /tasks 前缀，见 MPT download_video 文档）
    rel = final_rel.lstrip("/")
    if rel.startswith("tasks/"):
        rel = rel[len("tasks/"):]
    with urllib.request.urlopen(f"{MPT}/api/v1/download/{rel}", timeout=120) as r:
        (d / "final_mpt.mp4").write_bytes(r.read())
    mb = (d / "final_mpt.mp4").stat().st_size / 1024 / 1024
    meta_f = d / "meta.json"
    meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
    meta.update({"renderer": "mpt", "mpt_task": task_id, "stage": "rendered"})
    meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] MPT 成片: {d / 'final_mpt.mp4'} ({mb:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[1])
