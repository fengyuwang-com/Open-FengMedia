#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本机排程执行器：仅在总开关开启、排程到点且任务已加工完成时触发自动发布。"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
HARNESS = BASE / "pipeline" / "fenglin_harness.py"
JOBS_FILE = BASE / "content" / "harness" / "jobs.json"
CONTROL_FILE = BASE / "content" / "harness" / "control.json"


def due_jobs() -> list[str]:
    try:
        control = json.loads(CONTROL_FILE.read_text(encoding="utf-8"))
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not control.get("auto_publish"):
        return []
    now = datetime.now().astimezone()
    due: list[str] = []
    for job in data.get("jobs", []):
        if job.get("status") != "scheduled" or not job.get("scheduled_at"):
            continue
        try:
            when = datetime.fromisoformat(job["scheduled_at"])
            when = when.astimezone() if when.tzinfo else when.replace(tzinfo=now.tzinfo)
        except ValueError:
            continue
        if when <= now:
            due.append(job["id"])
    return due


def tick() -> None:
    for task_id in due_jobs():
        print(f"[DUE] {task_id} → 自动发布", flush=True)
        subprocess.run([sys.executable, str(HARNESS), "release", "--id", task_id], cwd=BASE)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", action="store_true", help="持续运行，每 30 秒检查一次")
    args = parser.parse_args()
    if not args.loop:
        tick(); return
    print("[Fenglin Worker] 已启动；总开关关闭时不会执行任何自动发布。", flush=True)
    while True:
        tick()
        time.sleep(30)


if __name__ == "__main__":
    main()
