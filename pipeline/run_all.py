#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线全自动流水线 — 总编排器

用法:
  python pipeline/run_all.py            # 全自动: 取第一个待处理选题→脚本→TTS→成片→登记
  python pipeline/run_all.py --tid t003 # 指定选题
  python pipeline/run_all.py --full     # 含爬虫的全自动
  python pipeline/run_all.py --project 2026-09-06_平台杀熟          # 项目制全流程（make_project: tts→cards→slides→render→review + step8 归集）
  python pipeline/run_all.py --project 2026-09-06_平台杀熟 render   # 只跑到指定阶段
  python pipeline/run_all.py --project <名> --publish               # 归集后再 step4 发布登记

跑完后用 fengmedia-publish skill 发B站（AUTO_PUBLISH=1）。
"""
import json
import subprocess
import sys
from pathlib import Path

# Windows 控制台 GBK 防爆
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
PY = sys.executable


def sh(*args):
    r = subprocess.run(
        [PY, *args],
        capture_output=True, text=True,
        encoding="utf-8", errors="replace",
        cwd=str(BASE),
    )
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode, out


def find_latest_tid() -> str | None:
    """从 output 目录找最新的 tid。"""
    outdir = BASE / "pipeline" / "output"
    metas = sorted(outdir.glob("t*/meta.json"), key=lambda p: p.stat().st_mtime)
    if not metas:
        return None
    return json.loads(metas[-1].read_text(encoding="utf-8")).get("id")


PROJECT_STAGES = ["tts", "cards", "slides", "render", "poster", "package", "review"]


def run_project(pid: str, until: str = "review", publish: bool = False):
    """项目制路线：对 projects/<pid>/ 逐阶段调 make_project，最后 step8 归集。

    旧链路（--tid / --full / 默认）完全不受影响。"""
    proj = BASE / "projects" / pid
    if not (proj / "文案.md").exists():
        print(f"[ERR] projects/{pid}/文案.md 不存在")
        sys.exit(1)
    if until not in PROJECT_STAGES:
        print(f"[ERR] 阶段必须是 {'|'.join(PROJECT_STAGES)} 之一，收到: {until}")
        sys.exit(1)
    stages = PROJECT_STAGES[:PROJECT_STAGES.index(until) + 1]
    print(f"=== [run_all] 项目制流程 {pid}: {'→'.join(stages)} + step8 归集 ===")
    for i, st in enumerate(stages, 1):
        code, out = sh("pipeline/make_project.py", pid, st)
        print(f"\n--- [{i}/{len(stages)+1}] make_project {st} exit={code} ---\n"
              + "\n".join(out.strip().splitlines()[-5:]))
        if code != 0:
            print(f"\n[ABORT] make_project {st} 失败, 流水线中止")
            sys.exit(code)
    code, out = sh("pipeline/step8_flatten.py", pid)
    print(f"\n--- [{len(stages)+1}/{len(stages)+1}] step8_flatten exit={code} ---\n"
          + "\n".join(out.strip().splitlines()[-8:]))
    if code != 0:
        sys.exit(code)
    if publish:
        code, out = sh("pipeline/step4_queue.py", "--project", pid)
        print(f"\n--- [publish] step4_queue --project exit={code} ---\n"
              + "\n".join(out.strip().splitlines()[-5:]))
    print(f"\n=== [run_all] 项目 {pid} 完成 ===")
    print(f"成片: projects/{pid}/final.mp4")


def main():
    args = sys.argv[1:]
    tid = None

    if "--project" in args:
        i = args.index("--project")
        pid = args[i + 1] if len(args) > i + 1 else ""
        until = "review"
        publish = "--publish" in args
        # 阶段参数：--project 后第二个位置参数（非 -- 开头）
        rest = [a for a in args[i + 2:] if not a.startswith("--") and a not in ("",)]
        if rest:
            until = rest[0]
        run_project(pid, until, publish)
        return

    if "--tid" in args:
        tid = args[args.index("--tid") + 1]
        steps = ["step2_tts.py", "step3c_mpt.py", "step8_flatten.py", "step4_queue.py"]
        print(f"=== [run_all] 指定选题 {tid}, 从 TTS 开始 ===")
    elif "--full" in args:
        steps = ["step0_crawl.py", "step1_script.py", "step1b_images.py", "step2_tts.py", "step3c_mpt.py", "step8_flatten.py", "step4_queue.py", "step5_publish.py", "step6_feedback.py", "step7_embed.py"]
        print("=== [run_all] A线全自动(爬取+成片+镜像+发布+回流+网站嵌入)开始 ===")
    else:
        steps = ["step1_script.py", "step1b_images.py", "step2_tts.py", "step3c_mpt.py", "step8_flatten.py", "step4_queue.py", "step5_publish.py", "step6_feedback.py", "step7_embed.py"]
        print("=== [run_all] A线全自动开始（含镜像+发布+回流+网站嵌入） ===")

    for i, step in enumerate(steps, 1):
        # step1/step0/step6/step7 不需要 tid 参数（回流/嵌入自己扫全量）
        if step in ("step1_script.py", "step0_crawl.py", "step6_feedback.py", "step7_embed.py"):
            cmd = [f"pipeline/{step}"]
        else:
            # step2/3/4 需要 tid
            if not tid:
                tid = find_latest_tid()
            cmd = [f"pipeline/{step}", tid] if tid else [f"pipeline/{step}"]

        code, out = sh(*cmd)
        tail = "\n".join(out.strip().splitlines()[-5:])
        print(f"\n--- [{i}/{len(steps)}] {step} exit={code} ---\n{tail}")

        if code != 0:
            # MPT 没启动（exit 2）→ 自动降级到 HyperFrames 分层路线
            if step == "step3c_mpt.py" and code == 2 and tid:
                print("[FALLBACK] MPT 未启动，改走 step3b_hypeframe.py")
                code, out = sh(f"pipeline/step3b_hypeframe.py", tid)
                print(f"\n--- [fallback] step3b_hypeframe.py exit={code} ---\n" +
                      "\n".join(out.strip().splitlines()[-5:]))
            if code != 0:
                print(f"\n[ABORT] {step} 失败, 流水线中止")
                sys.exit(code)

        # step1 完成后, 从 output 找到刚生成的 tid
        if step == "step1_script.py":
            tid = find_latest_tid()
            if tid:
                print(f"[INFO] 处理选题: {tid}")

    if not tid:
        tid = find_latest_tid() or "?"

    print(f"\n=== [run_all] 完成: {tid} ===")
    print(f"视频: pipeline/output/{tid}/final.mp4")
    print("下一步: AUTO_PUBLISH=1 python tools/social-auto-upload/batch_upload_v4_cover_api.py")


if __name__ == "__main__":
    main()
