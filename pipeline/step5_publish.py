#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线 — 阶段5：自动发布（B站 + Newsletter）

输入: pipeline/output/<tid>/final.mp4 + meta.json (step4 产出)
执行:
  1. B站发布 → social-auto-upload batch_upload_v4_cover_api.py
  2. Newsletter → Listmonk API 创建 campaign 并发送
  3. 更新 meta.json: stage=published
依赖: step4_queue.py 必须先跑（有 upload_data.json）
环境变量（Newsletter，可选）:
  LISTMONK_URL      默认 http://localhost:9000
  LISTMONK_PASSWORD 必须设置
用法:
  python pipeline/step5_publish.py t003
  python pipeline/step5_publish.py t003 --bilibili-only
  python pipeline/step5_publish.py t003 --newsletter-only
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
UPLOAD_DATA = BASE / "tools" / "social-auto-upload" / "upload_data.json"
LISTMONK_SCRIPTS = BASE.parent / "FengOffice" / "newsletter" / "scripts"

# ── B站发布 ──

def publish_bilibili(tid: str) -> bool:
    """调用 social-auto-upload 发布 B站。"""
    print("[..] 发布 B站 ...")
    py = sys.executable
    script = BASE / "tools" / "social-auto-upload" / "batch_upload_v4_cover_api.py"
    if not script.exists():
        print(f"[ERR] 找不到 {script}")
        return False

    # 确保 upload_data.json 里有这条
    data = json.loads(UPLOAD_DATA.read_text(encoding="utf-8"))
    d = OUT / tid
    final = str(d / "final.mp4").replace("\\", "/")
    target = [v for v in data["videos"] if v["file"] == final]
    if not target:
        print(f"[ERR] {tid} 不在 upload_data.json 中")
        return False

    # 算 START_FROM（最后一条视频的索引）
    idx = data["videos"].index(target[0]) + 1
    env = os.environ.copy()
    env["AUTO_PUBLISH"] = "1"
    env["START_FROM"] = str(idx)

    r = subprocess.run(
        [py, str(script)],
        cwd=str(script.parent),
        env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=300,
    )
    if r.returncode == 0:
        print(f"[OK] B站发布成功: {tid}")
        return True
    else:
        print(f"[ERR] B站发布失败 (exit={r.returncode})")
        tail = "\n".join(r.stdout.splitlines()[-5:]) if r.stdout else ""
        print(f"  {tail}")
        return False


def publish_bilibili_project(pid: str) -> bool:
    """新轨：projects/<pid>/ 成片（step4_queue --project 已登记进 upload_data.json）。
    与旧轨同一发布脚本，只是按项目夹路径找条目。"""
    print("[..] 发布 B站（项目制） ...")
    py = sys.executable
    script = BASE / "tools" / "social-auto-upload" / "batch_upload_v4_cover_api.py"
    if not script.exists():
        print(f"[ERR] 找不到 {script}")
        return False

    data = json.loads(UPLOAD_DATA.read_text(encoding="utf-8"))
    final = str(BASE / "projects" / pid / "final.mp4").replace("\\", "/")
    target = [v for v in data["videos"] if v["file"].endswith(f"projects/{pid}/final.mp4")
              or v["file"] == final]
    if not target:
        print(f"[ERR] {pid} 不在 upload_data.json 中，先跑 step4_queue --project {pid}")
        return False

    idx = data["videos"].index(target[0]) + 1
    env = os.environ.copy()
    env["AUTO_PUBLISH"] = "1"
    env["START_FROM"] = str(idx)

    r = subprocess.run(
        [py, str(script)],
        cwd=str(script.parent),
        env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=300,
    )
    if r.returncode == 0:
        print(f"[OK] B站发布成功: {pid}")
        state = BASE / "projects" / pid / "qa" / "publish_state.json"
        if state.exists():
            import json as _json
            st = _json.loads(state.read_text(encoding="utf-8"))
            st["stage"] = "published"
            st["published_at"] = datetime.now().isoformat(timespec="seconds")
            state.write_text(_json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    print(f"[ERR] B站发布失败 (exit={r.returncode})")
    tail = "\n".join(r.stdout.splitlines()[-5:]) if r.stdout else ""
    print(f"  {tail}")
    return False


# ── Newsletter 发布 ──

def build_newsletter_body(d: Path, meta: dict) -> str | None:
    """从脚本构建 newsletter HTML body。"""
    script = d / "script.md"
    if not script.exists():
        return None

    text = script.read_text(encoding="utf-8")
    title = meta.get("title", "")
    duration = meta.get("duration_s", 0)
    mins = int(duration // 60)
    secs = int(duration % 60)

    # 提取正文（去掉标题/引用行）
    lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith(("#", ">", "|", "---")):
            continue
        if s.startswith("- "):
            lines.append(f"<li>{s[2:]}</li>")
        elif lines and lines[-1].endswith("</li>"):
            lines.append(f"<p>{s}</p>")
        else:
            lines.append(f"<p>{s}</p>")

    body = "\n".join(lines)
    if not body.strip():
        return None

    html = f"""
<div style="font-family:-apple-system,sans-serif;max-width:640px;margin:0 auto;padding:20px">
  <h2 style="color:#1a1d23;border-bottom:2px solid #f59e0b;padding-bottom:8px">
    🎬 {title}
  </h2>
  <p style="color:#6b7280;font-size:13px">视频时长 {mins}:{secs:02d} · 自动生成于 {datetime.now().strftime('%Y-%m-%d')}</p>
  <div style="margin-top:16px;line-height:1.8;font-size:15px">
    {body}
  </div>
  <hr style="margin:24px 0;border:none;border-top:1px solid #e5e7eb">
  <p style="color:#9ca3af;font-size:12px;text-align:center">
    此内容同步发布于 <a href="https://www.fengyuwang.com" style="color:#3b82f6">fengyuwang.com</a> ·
    <a href="https://space.bilibili.com/" style="color:#3b82f6">B站主页</a>
  </p>
</div>"""
    return html


def publish_newsletter(tid: str, meta: dict, dry_run: bool = False) -> bool:
    """通过 Listmonk API 发送 newsletter（session-based auth）。"""
    print("[..] 发送 Newsletter ...")

    listmonk_pass = os.environ.get("LISTMONK_PASSWORD") or os.environ.get("LISTMONK_API_PASSWORD", "<你的口令>")
    listmonk_url = os.environ.get("LISTMONK_URL", "http://localhost:9000")
    listmonk_user = os.environ.get("LISTMONK_USERNAME", "admin")

    # 检查 Listmonk 是否在线
    try:
        import requests
        s = requests.Session()
        # Session-based auth: 先登录获取 cookie
        login_resp = s.post(f"{listmonk_url}/admin/login",
                          data={"username": listmonk_user, "password": listmonk_pass},
                          timeout=5)
        if login_resp.status_code != 200:
            print("[SKIP] Listmonk 登录失败")
            return False
    except Exception:
        print("[SKIP] Listmonk 未在线")
        return False

    # 构建 body
    d = OUT / tid
    body = build_newsletter_body(d, meta)
    if not body:
        print("[SKIP] 无法构建 newsletter body")
        return False

    title = meta.get("title", tid)
    subject = f"🎬 {title}"

    # 用 session-based auth 调用 Listmonk API
    import requests as req
    listmonk_url = os.environ.get("LISTMONK_URL", "http://localhost:9000")
    listmonk_user = os.environ.get("LISTMONK_USERNAME", "admin")
    listmonk_pass = os.environ.get("LISTMONK_PASSWORD", "<你的口令>")

    try:
        s = req.Session()
        s.post(f"{listmonk_url}/admin/login",
               data={"username": listmonk_user, "password": listmonk_pass}, timeout=5)

        # 找到默认列表
        resp = s.get(f"{listmonk_url}/api/lists", timeout=10)
        lists = resp.json().get("data", {}).get("results", [])
        if not lists:
            print("[SKIP] Listmonk 里没有列表")
            return False
        list_id = lists[0]["id"]
        list_name = lists[0]["name"]
        print(f"  → 列表: {list_name} (ID={list_id})")

        if dry_run:
            print(f"  [DRY RUN] 会创建: subject={subject}")
            return True

        # 创建 campaign
        resp = s.post(f"{listmonk_url}/api/campaigns", json={
            "name": subject,
            "subject": subject,
            "lists": [list_id],
            "content": {"content_type": "html", "body": body},
        }, timeout=10)
        camp = resp.json()["data"]
        camp_id = camp["id"]
        print(f"  → Campaign 已创建 (ID={camp_id})")

        # 立即发送
        resp = s.put(f"{listmonk_url}/api/campaigns/{camp_id}/status", json={
            "status": "running",
        }, timeout=10)
        if resp.status_code == 200:
            print(f"[OK] Newsletter 已发送: {subject}")
            return True
        else:
            print(f"[ERR] 发送失败: {resp.status_code}")
            return False

        if resp.status_code == 200:
            print(f"[OK] Newsletter 已发送: {subject}")
            return True
        else:
            print(f"[ERR] 发送失败: {resp.status_code}")
            return False

    except Exception as e:
        print(f"[ERR] Newsletter 异常: {e}")
        return False


# ── 主流程 ──

def main(tid: str, mode: str = "all"):
    d = OUT / tid
    meta_f = d / "meta.json"
    if not meta_f.exists():
        print(f"[ERR] {meta_f} 不存在")
        sys.exit(1)

    meta = json.loads(meta_f.read_text(encoding="utf-8"))
    title = meta.get("title", tid)
    print(f"=== 发布: {title} ({tid}) ===\n")

    results = {"bilibili": None, "newsletter": None}

    # B站
    if mode in ("all", "bilibili"):
        results["bilibili"] = publish_bilibili(tid)

    # Newsletter
    if mode in ("all", "newsletter"):
        results["newsletter"] = publish_newsletter(tid, meta)

    # 更新 meta
    meta["stage"] = "published"
    meta["published_at"] = datetime.now().isoformat(timespec="seconds")
    meta["publish_results"] = results
    meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # 汇总
    print(f"\n=== 发布结果 ===")
    print(f"B站:     {'✅' if results['bilibili'] else '❌' if results['bilibili'] is False else '⏭️ 跳过'}")
    print(f"Newsletter: {'✅' if results['newsletter'] else '❌' if results['newsletter'] is False else '⏭️ 跳过'}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--project":
        # 新轨: python step5_publish.py --project 2026-09-06_平台杀熟
        ok = publish_bilibili_project(sys.argv[2])
        sys.exit(0 if ok else 1)
    if len(sys.argv) < 2:
        print("用法: python step5_publish.py <tid> [--bilibili-only|--newsletter-only]\n"
              "      python step5_publish.py --project <项目名>")
        sys.exit(1)
    tid = sys.argv[1]
    mode = "all"
    if "--bilibili-only" in sys.argv:
        mode = "bilibili"
    elif "--newsletter-only" in sys.argv:
        mode = "newsletter"
    main(tid, mode)
