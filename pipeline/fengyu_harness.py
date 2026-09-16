#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
丰羽 AI Harness（本机执行器）

只从配置的“已授权思想资产区”检索材料。A 线产出的每个任务都带 lineage.json；
没有可追溯观点资产时，系统只能进入待补充队列，不能冒充丰羽自动发表立场。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE / "config"
HARNESS_DIR = BASE / "content" / "harness"
LOCAL_CONFIG = CONFIG_DIR / "harness.local.json"
CONTROL_FILE = HARNESS_DIR / "control.json"
JOBS_FILE = HARNESS_DIR / "jobs.json"
OUT = BASE / "pipeline" / "output"

DEFAULT_CONTROL = {
    "auto_publish": False,
    "schedule_enabled": True,
    "timezone": "Asia/Shanghai",
}
DEFAULT_MODEL = {
    "endpoint": "https://opencode.ai/zen/go/v1/chat/completions",
    "model": "glm-5.2",
    "asset_roots": [],
    "max_assets": 6,
    "max_excerpt_chars": 1800,
}
PRIVATE_PATTERNS = [
    r"sk-[A-Za-z0-9_-]{12,}",
    r"(?i)(password|secret|api[_-]?key)\s*[:=]",
    r"(?<!\d)1[3-9]\d{9}(?!\d)",
    r"\b\d{17}[\dXx]\b",
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def ensure_dirs() -> None:
    HARNESS_DIR.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)


def read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def control() -> dict[str, Any]:
    ensure_dirs()
    stored = read_json(CONTROL_FILE, {})
    return {**DEFAULT_CONTROL, **stored}


def jobs() -> list[dict[str, Any]]:
    ensure_dirs()
    data = read_json(JOBS_FILE, {"jobs": []})
    return data.get("jobs", []) if isinstance(data, dict) else []


def save_jobs(items: list[dict[str, Any]]) -> None:
    write_json(JOBS_FILE, {"jobs": items, "updated_at": now_iso()})


def get_job(task_id: str) -> dict[str, Any]:
    for job in jobs():
        if job.get("id") == task_id:
            return job
    raise RuntimeError(f"找不到任务：{task_id}")


def update_job(task_id: str, **changes: Any) -> dict[str, Any]:
    items = jobs()
    for index, job in enumerate(items):
        if job.get("id") == task_id:
            items[index] = {**job, **changes, "updated_at": now_iso()}
            save_jobs(items)
            return items[index]
    raise RuntimeError(f"找不到任务：{task_id}")


def model_config() -> dict[str, Any]:
    cfg = {**DEFAULT_MODEL, **read_json(LOCAL_CONFIG, {})}
    # 兼容旧名：本机若仍存着 FENGLIN_LLM_API_KEY 也认，新名优先
    key = (os.environ.get("FENGYU_LLM_API_KEY")
           or os.environ.get("FENGLIN_LLM_API_KEY")
           or str(cfg.get("api_key", "")))
    if not key:
        raise RuntimeError(
            "未配置模型密钥。请将密钥写入环境变量 FENGYU_LLM_API_KEY，"
            "或写入已忽略的 config/harness.local.json。"
        )
    cfg["api_key"] = key
    return cfg


def contains_private_data(text: str) -> bool:
    return any(re.search(pattern, text) for pattern in PRIVATE_PATTERNS)


def normalise_terms(text: str) -> set[str]:
    chinese = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    english = re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", text.lower())
    return set(chinese + english)


def authorised_assets(cfg: dict[str, Any], event: str) -> list[dict[str, str]]:
    event_terms = normalise_terms(event)
    candidates: list[tuple[int, Path, str]] = []
    for root_text in cfg.get("asset_roots", []):
        root = Path(root_text)
        if not root.is_absolute():
            root = BASE / root
        if not root.exists():
            continue
        iterator = [root] if root.is_file() else root.rglob("*")
        for path in iterator:
            if not path.is_file() or path.suffix.lower() not in {".md", ".txt"}:
                continue
            lowered = str(path).lower()
            if any(blocked in lowered for blocked in ("private", "secret", ".env", "credential")):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if not text.strip() or contains_private_data(text):
                continue
            score = len(event_terms & normalise_terms(path.stem + "\n" + text[:6000]))
            if score:
                candidates.append((score, path, text))
    candidates.sort(key=lambda item: (item[0], item[1].stat().st_mtime), reverse=True)
    selected = candidates[: int(cfg.get("max_assets", 6))]
    limit = int(cfg.get("max_excerpt_chars", 1800))
    return [
        {
            "path": str(path.relative_to(BASE)) if path.is_relative_to(BASE) else str(path),
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
            "excerpt": text[:limit],
            "match_score": str(score),
        }
        for score, path, text in selected
    ]


def call_model(cfg: dict[str, Any], event: str, assets: list[dict[str, str]]) -> dict[str, Any]:
    asset_text = "\n\n".join(
        f"[资产 {i + 1} | {asset['path']} | hash {asset['sha256']}]\n{asset['excerpt']}"
        for i, asset in enumerate(assets)
    )
    # 职责边界（2026-09-09 丰羽口谕备注）：Harness 是“编辑器/执行器”，只产出待发草稿，
    # 不扮演丰羽本人与用户对话；第一人称对话归 ai-feng/src/persona（WebUI 与丰羽对话页）。
    # 夺舍式“他如何如何”穿帮属于 ai-feng 人格链，已由 strip_third_person 出库闸兜底，此处不改职责。
    system = """你是丰羽的数字分身编辑器，不是替丰羽编造内心立场的机器。
你只能依据用户提供的“已授权思想资产”与事件材料输出内容。所有关键判断都必须能回指资产。
如果资产不能支撑对事件的真实评价，decision 必须是 abstain，并说明丰羽还需要补充什么想法。
script_markdown/douyin_copy 等成稿字段一律用丰羽第一人称写（只讲“我”，不讲“他/丰羽如何如何”）。
不得输出私人资料、密钥、电话、地址、证件、第三方私密信息。
请只输出一个 JSON 对象，字段必须是：decision、matching_reason、source_refs、new_claims、title、description、tags、script_markdown、douyin_copy、youtube_title_en、youtube_description_en、youtube_script_en。
decision 只能是 draft 或 abstain；source_refs 只能引用给定资产路径；script_markdown 必须以 # 标题开始，并使用多个 ## 小节。"""
    user = f"事件：{event}\n\n已授权思想资产：\n{asset_text}"
    payload = {
        "model": cfg["model"],
        "temperature": 0.55,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    req = urllib.request.Request(
        str(cfg["endpoint"]),
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"模型接口返回 HTTP {exc.code}，请检查模型名与本机私密配置。") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"模型接口不可达：{exc.reason}") from exc
    content = raw.get("choices", [{}])[0].get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("模型没有返回可用文本。")
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I)
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError("模型返回的内容不是有效 JSON；任务未进入发布链。") from exc


def create_draft(event: str, scheduled_at: str | None) -> dict[str, Any]:
    cfg = model_config()
    assets = authorised_assets(cfg, event)
    if not assets:
        task_id = "a" + datetime.now().strftime("%Y%m%d%H%M%S")
        job = {
            "id": task_id,
            "line": "A",
            "event": event,
            "status": "needs_fengyu_input",
            "scheduled_at": scheduled_at or "",
            "created_at": now_iso(),
            "reason": "没有找到匹配的已授权思想资产；系统不能替丰羽编造立场。",
        }
        items = jobs(); items.append(job); save_jobs(items)
        return job
    result = call_model(cfg, event, assets)
    task_id = "a" + datetime.now().strftime("%Y%m%d%H%M%S")
    if result.get("decision") != "draft" or contains_private_data(json.dumps(result, ensure_ascii=False)):
        job = {
            "id": task_id,
            "line": "A",
            "event": event,
            "status": "needs_fengyu_input",
            "scheduled_at": scheduled_at or "",
            "created_at": now_iso(),
            "reason": result.get("matching_reason", "模型未能证实这条内容属于丰羽已有判断。"),
        }
        items = jobs(); items.append(job); save_jobs(items)
        return job

    task_dir = OUT / task_id
    task_dir.mkdir(parents=True, exist_ok=False)
    source_refs = [asset for asset in assets if asset["path"] in set(result.get("source_refs", []))]
    if not source_refs:
        source_refs = assets
    lineage = {
        "event": event,
        "source_assets": [{k: asset[k] for k in ("path", "sha256", "match_score")} for asset in source_refs],
        "matching_reason": result.get("matching_reason", ""),
        "new_claims": result.get("new_claims", []),
        "privacy_check": "passed",
        "publish_mode": "auto" if control()["auto_publish"] else "ready_for_click",
        "created_at": now_iso(),
    }
    platform_pack = {
        "bilibili": {"title": result.get("title", event)[:80], "description": result.get("description", ""), "tags": result.get("tags", [])},
        "douyin": {"title": result.get("title", event)[:55], "copy": result.get("douyin_copy", ""), "frame": "9:16", "status": "planned"},
        "youtube": {"title": result.get("youtube_title_en", ""), "description": result.get("youtube_description_en", ""), "script_en": result.get("youtube_script_en", ""), "subtitle_language": "zh-CN", "status": "planned"},
    }
    (task_dir / "script.md").write_text(str(result.get("script_markdown", "")), encoding="utf-8")
    write_json(task_dir / "lineage.json", lineage)
    write_json(task_dir / "platforms.json", platform_pack)
    meta = {
        "id": task_id,
        "title": platform_pack["bilibili"]["title"],
        "line": "A",
        "stage": "drafted",
        "needs_review": False,
        "harness_id": task_id,
        "event": event,
        "scheduled_at": scheduled_at or "",
        "publish_mode": lineage["publish_mode"],
        "created_at": now_iso(),
    }
    write_json(task_dir / "meta.json", meta)
    job = {
        "id": task_id,
        "line": "A",
        "event": event,
        "title": meta["title"],
        "status": "drafted",
        "scheduled_at": scheduled_at or "",
        "created_at": now_iso(),
        "evidence_count": len(source_refs),
        "task_dir": str(task_dir.relative_to(BASE)),
    }
    items = jobs(); items.append(job); save_jobs(items)
    return job


def run_step(script: str, task_id: str) -> None:
    result = subprocess.run(
        [sys.executable, str(BASE / "pipeline" / script), task_id],
        cwd=BASE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-1200:].strip()
        raise RuntimeError(f"{script} 失败（exit={result.returncode}）：{detail}")


def process_task(task_id: str) -> dict[str, Any]:
    job = get_job(task_id)
    if job.get("status") == "needs_fengyu_input":
        raise RuntimeError("该任务没有足够的丰羽观点资产，不能进入生产链。")
    update_job(task_id, status="processing", last_error="")
    try:
        for script in ("step1b_images.py", "step2_tts.py", "step3_render.py", "step4_queue.py"):
            run_step(script, task_id)
        auto = bool(control()["auto_publish"])
        mode = "auto" if auto else "ready_for_click"
        if auto and job.get("scheduled_at"):
            update_job(task_id, status="scheduled", publish_mode=mode)
        elif auto:
            update_job(task_id, status="ready_to_publish", publish_mode=mode)
            return release_task(task_id)
        else:
            update_job(task_id, status="ready_for_click", publish_mode=mode)
        return get_job(task_id)
    except Exception as exc:
        update_job(task_id, status="failed", last_error=str(exc))
        raise


def release_task(task_id: str) -> dict[str, Any]:
    job = get_job(task_id)
    if job.get("status") not in {"ready_for_click", "ready_to_publish", "scheduled", "queued"}:
        raise RuntimeError(f"当前状态不能发布：{job.get('status')}")
    auto = bool(control()["auto_publish"])
    update_job(task_id, status="publishing", last_error="")
    env = os.environ.copy()
    if auto:
        env["AUTO_PUBLISH"] = "1"
    else:
        env.pop("AUTO_PUBLISH", None)
    command = [sys.executable, str(BASE / "tools" / "social-auto-upload" / "batch_upload_v4_cover_api.py"), "--harness-id", task_id]
    result = subprocess.run(
        command,
        cwd=BASE,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-1200:].strip()
        update_job(task_id, status="failed", last_error=f"发布器 exit={result.returncode}")
        raise RuntimeError(f"发布器失败（exit={result.returncode}）：{detail}")
    upload_data = read_json(BASE / "tools" / "social-auto-upload" / "upload_data.json", {"videos": []})
    item = next((video for video in upload_data.get("videos", []) if video.get("harness_id") == task_id), {})
    was_published = bool(item.get("published"))
    update_job(
        task_id,
        status="published" if was_published else "ready_for_click",
        publish_mode="auto" if auto else "ready_for_click",
    )
    return get_job(task_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fengyu local AI harness")
    subs = parser.add_subparsers(dest="command", required=True)
    draft = subs.add_parser("draft", help="根据事件和授权思想资产生成 A 线草稿")
    draft.add_argument("--event", required=True)
    draft.add_argument("--schedule", default="", help="ISO 8601 本地时间")
    process = subs.add_parser("process", help="把草稿加工为成片与发布队列")
    process.add_argument("--id", required=True)
    release = subs.add_parser("release", help="按总开关打开自动发布或等待丰羽点击发表")
    release.add_argument("--id", required=True)
    subs.add_parser("status", help="输出本机控制状态")
    args = parser.parse_args()
    if args.command == "draft":
        out = create_draft(args.event, args.schedule or None)
    elif args.command == "process":
        out = process_task(args.id)
    elif args.command == "release":
        out = release_task(args.id)
    else:
        out = {"control": control(), "jobs": jobs()}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
