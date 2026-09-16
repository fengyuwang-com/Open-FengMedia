#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线全自动流水线 — 阶段4：成片→发布登记

输入: pipeline/output/<tid>/final.mp4 + meta.json（旧轨）
      或 projects/<项目>/final.mp4 + 文案.md（新轨，2026-09 并轨）
输出:
  - content/queue/README.md 追加一行（状态⏳待发）
  - tools/social-auto-upload/upload_data.json 追加视频条目
之后跑 fengmedia-publish skill 即全自动发B站。

用法:
  python pipeline/step4_queue.py t003                  # 旧轨
  python pipeline/step4_queue.py --project 2026-09-06_平台杀熟   # 新轨（项目夹）
"""
import json
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
PROJECTS = BASE / "projects"
UPLOAD_DATA = BASE / "tools" / "social-auto-upload" / "upload_data.json"
QUEUE_README = BASE / "content" / "queue" / "README.md"


def main(tid: str):
    d = OUT / tid
    meta_f = d / "meta.json"
    # 成品优先级：MPT 真实素材 > 分层版 > PPT 兜底（2026-09）
    final = next((c for c in (d / "final_mpt.mp4", d / "final_hypeframes.mp4", d / "final.mp4") if c.exists()), d / "final.mp4")
    if not meta_f.exists() or not final.exists():
        print("[ERR] 缺成品或 meta.json。先跑 step3b/step3c")
        sys.exit(1)

    meta = json.loads(meta_f.read_text(encoding="utf-8"))
    if meta.get("needs_review"):
        print("[HOLD] ⚠️ 敏感题 needs_review=true，已停止自动登记。等人工审核后重跑。")
        sys.exit(3)
    # B1: divergent 稿安全闸——ready_for_click 只登记停点，绝不自动进上传链
    if meta.get("publish_mode") == "ready_for_click":
        print("[HOLD] ⚠️ publish_mode=ready_for_click（人工点击闸），已停止自动登记。等人工确认后重跑。")
        sys.exit(3)

    title = meta.get("title", tid)
    cover = _ensure_cover(d, title)
    desc = _desc_from_script(d)
    platforms = json.loads((d / "platforms.json").read_text(encoding="utf-8")) if (d / "platforms.json").exists() else {}
    bili = platforms.get("bilibili", {}) if isinstance(platforms, dict) else {}
    title = bili.get("title") or title
    desc = bili.get("description") or desc
    raw_tags = bili.get("tags", "商业,科技,艺术,时事评论,真实观点")
    tags = ",".join(raw_tags) if isinstance(raw_tags, list) else str(raw_tags)
    harness_id = meta.get("harness_id", "")
    publish_mode = meta.get("publish_mode", "ready_for_click")

    # 1) 追加 upload_data.json
    data = json.loads(UPLOAD_DATA.read_text(encoding="utf-8"))
    exists = any(v["file"] == str(final) for v in data["videos"])
    if not exists:
        record = {
            "file": str(final).replace("\\", "/"),
            "cover": str(cover).replace("\\", "/") if cover else "",
            "title": title,
            "desc": desc,
            "tags": tags,
        }
        if harness_id:
            record["harness_id"] = harness_id
            record["publish_mode"] = publish_mode
        data["videos"].append(record)
        UPLOAD_DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] upload_data.json 已追加: {title}")

    # 2) queue README 登记
    q = QUEUE_README.read_text(encoding="utf-8")
    queue_status = "🟢 已排程（A线自动）" if publish_mode == "auto" else "🟡 待丰羽点发布"
    row = f"| A-{tid} | {title} | pipeline/output/{tid}/final.mp4 | {cover.name if cover else '自动生成'} | — | {queue_status} |"
    if f"A-{tid} " not in q and f"| A-{tid} |" not in q:
        # 插在表格最后一行后
        lines = q.splitlines()
        last_table = max(i for i, ln in enumerate(lines) if ln.startswith("|"))
        lines.insert(last_table + 1, row)
        QUEUE_README.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"[OK] queue 已登记: A-{tid}")

    # 3) 更新 meta
    meta["stage"] = "scheduled" if publish_mode == "auto" and meta.get("scheduled_at") else "ready_for_click"
    meta["queued_at"] = datetime.now().isoformat(timespec="seconds")
    meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[DONE] 发布登记完成。下一步: AUTO_PUBLISH=1 START_FROM=%d 跑 fengmedia-publish" % (
        len(json.loads(UPLOAD_DATA.read_text(encoding='utf-8'))["videos"])))


def _ensure_cover(d: Path, title: str) -> Path | None:
    """没有封面就生成一张简单标题封面（ffmpeg 黑底金字, 与视频风格一致）。"""
    cover = d / "cover.jpg"
    if cover.exists():
        return cover
    ff = "ffmpeg"
    safe = title.replace(":", "：").replace("'", "")
    r = subprocess_run([
        ff, "-y",
        "-f", "lavfi", "-i", "color=c=0x0d0d12:s=1920x1080:d=1",
        "-vf", (
            f"drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='{safe}':"
            f"fontcolor=#FFD700:fontsize=64:x=(w-text_w)/2:y=(h-text_h)/2:"
            f"borderw=5:bordercolor=black"
        ),
        "-frames:v", "1", str(cover),
    ])
    if r and cover.exists():
        print(f"[OK] 封面已生成: {cover.name}")
        return cover
    return None


def _desc_from_script(d: Path) -> str:
    script = (d / "script.md")
    if not script.exists():
        return ""
    lines = script.read_text(encoding="utf-8").splitlines()
    body = [ln.strip() for ln in lines
            if ln.strip() and not ln.strip().startswith(("#", ">", "-", "|", "`"))]
    text = "".join(body)
    return text[:280] + ("…" if len(text) > 280 else "")


def subprocess_run(cmd):
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _project_title(p: Path, pid: str) -> str:
    f = p / "文案.md"
    if f.exists():
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("# "):
                return ln.strip()[2:].strip()
    return pid


def _project_desc(p: Path) -> str:
    f = p / "文案.md"
    if not f.exists():
        return ""
    body = [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith(("#", ">", "-", "|", "`"))]
    text = "".join(body)
    return text[:280] + ("…" if len(text) > 280 else "")


def main_project(pid: str):
    """新轨：projects/<pid>/ 项目夹 → 发布登记（与 main 同一落点：
    upload_data.json + queue README，后续 fengmedia-publish 无差别消费）。"""
    p = PROJECTS / pid
    final = next((c for c in (p / "final_mpt.mp4", p / "final_hypeframes.mp4",
                              p / "final.mp4") if c.exists()), None)
    if not (p / "文案.md").exists() or not final:
        print(f"[ERR] projects/{pid}/ 缺 文案.md 或 final.mp4。先跑 make_project render")
        sys.exit(1)

    title = _project_title(p, pid)
    cover = p / "cards" / "cover.jpg"
    desc = _project_desc(p)
    tags = "商业,科技,艺术,时事评论,真实观点"

    # 1) 追加 upload_data.json（按成片路径去重）
    data = json.loads(UPLOAD_DATA.read_text(encoding="utf-8"))
    if not any(v["file"] == str(final).replace("\\", "/") for v in data["videos"]):
        data["videos"].append({
            "file": str(final).replace("\\", "/"),
            "cover": str(cover).replace("\\", "/") if cover.exists() else "",
            "title": title,
            "desc": desc,
            "tags": tags,
        })
        UPLOAD_DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                               encoding="utf-8")
        print(f"[OK] upload_data.json 已追加: {title}")

    # 2) queue README 登记
    q = QUEUE_README.read_text(encoding="utf-8")
    row = f"| P-{pid} | {title} | projects/{pid}/final.mp4 | {cover.name if cover.exists() else '自动生成'} | — | 🟡 待丰羽点发布 |"
    if f"| P-{pid} |" not in q:
        lines = q.splitlines()
        last_table = max(i for i, ln in enumerate(lines) if ln.startswith("|"))
        lines.insert(last_table + 1, row)
        QUEUE_README.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"[OK] queue 已登记: P-{pid}")

    # 3) 项目夹落发布标记（不碰 audio/ 与 final.mp4 本体）
    (p / "qa").mkdir(exist_ok=True)
    (p / "qa" / "publish_state.json").write_text(json.dumps({
        "stage": "ready_for_click",
        "queued_at": datetime.now().isoformat(timespec="seconds"),
        "upload_data_index": len(data["videos"]),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[DONE] 发布登记完成。下一步: AUTO_PUBLISH=1 START_FROM=%d 跑 fengmedia-publish" % len(data["videos"]))


if __name__ == "__main__":
    argv = sys.argv[1:]
    if argv and argv[0] == "--project":
        if len(argv) < 2:
            print("用法: python step4_queue.py --project <项目名>")
            sys.exit(1)
        main_project(argv[1])
    else:
        main(sys.argv[1])
