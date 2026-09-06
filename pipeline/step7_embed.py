#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动更新 fengyuwang.com 视频嵌入区

读取 pipeline/output/*/meta.json，生成最新的视频嵌入 HTML，
替换 mkt.html 中 #video-grid 的内容。

用法:
  python pipeline/step7_embed.py
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "pipeline" / "output"
MKT_EN = Path(r"C~/fengyuwang_com/en/mkt.html")
MKT_ZH = Path(r"C~/fengyuwang_com/zh-cn/mkt.html")

# B站 BV 号映射（pipeline output tid → bilibili BV号）
# 从 content/queue/README.md 提取
QUEUE_README = BASE / "content" / "queue" / "README.md"


def extract_bvid_mapping() -> dict[str, str]:
    """从多个来源提取 tid → BV号 映射。"""
    mapping = {}

    # 来源1: bilibili_stats.json（step6 产出）
    stats_file = OUTPUT / "bilibili_stats.json"
    if stats_file.exists():
        try:
            stats = json.loads(stats_file.read_text(encoding="utf-8"))
            # 反向映射: BV号 → 从 meta.json 找 tid
            for d in OUTPUT.iterdir():
                meta_f = d / "meta.json"
                if not meta_f.exists():
                    continue
                meta = json.loads(meta_f.read_text(encoding="utf-8"))
                title = meta.get("title", "")
                tid = meta.get("id", "")
                if not tid or not title:
                    continue
                # 在 stats 里找匹配的 BV号
                for bvid, s in stats.items():
                    if tid not in mapping:
                        mapping[tid] = bvid
                        break
        except Exception:
            pass

    # 来源2: queue README
    if QUEUE_README.exists():
        text = QUEUE_README.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "|" not in line:
                continue
            cells = [c.strip() for c in line.split("|") if c.strip()]
            if len(cells) < 3:
                continue
            bv_match = re.search(r"BV[a-zA-Z0-9]{10}", line)
            if bv_match:
                bvid = bv_match.group(0)
                tid_match = re.search(r"A-(t\d+)", cells[0])
                if tid_match:
                    mapping[tid_match.group(1)] = bvid
    return mapping


def get_videos() -> list[dict]:
    """获取 pipeline 产出的视频列表。"""
    videos = []
    if not OUTPUT.exists():
        return videos
    for d in sorted(OUTPUT.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        meta_f = d / "meta.json"
        if not meta_f.exists():
            continue
        try:
            meta = json.loads(meta_f.read_text(encoding="utf-8"))
            if not meta.get("video"):
                continue
            final = d / "final.mp4"
            if not final.exists():
                continue
            videos.append(meta)
        except Exception:
            continue
    return videos


def build_video_grid(videos: list[dict], bvid_map: dict) -> str:
    """构建视频嵌入网格 HTML。"""
    cards = []
    for v in videos[:6]:
        tid = v.get("id", "")
        bvid = bvid_map.get(tid, "")
        title = v.get("title", tid)
        duration = v.get("duration_s", 0)
        mins = int(duration // 60)
        secs = int(duration % 60)
        images = v.get("images_count", 0)
        style = v.get("style", "")

        if bvid:
            embed = f'<iframe src="https://player.bilibili.com/player.html?bvid={bvid}&autoplay=0" style="position:absolute;top:0;left:0;width:100%;height:100%;border:none" allowfullscreen scrolling="no"></iframe>'
        else:
            embed = '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#94a3b8;font-size:24px">🎬</div>'

        desc_parts = [f"{mins}:{secs:02d}"]
        if style:
            desc_parts.append(style)
        if images:
            desc_parts.append(f"{images} images")
        desc_parts.append("AI auto-generated")

        card = f'''<div class="video-embed-card" style="background:rgba(255,255,255,.04);border-radius:14px;overflow:hidden;border:1px solid rgba(148,163,184,.08)">
							<div style="position:relative;padding-top:56.25%;background:#111">
								{embed}
							</div>
							<div style="padding:14px">
								<p style="color:#e5ecf4;font-size:14px;font-weight:600;margin:0">{title[:40]}</p>
								<p style="color:#94a3b8;font-size:12px;margin:6px 0 0">{" · ".join(desc_parts)}</p>
							</div>
						</div>'''
        cards.append(card)

    return '\n\t\t\t\t\t'.join(cards)


def update_mkt_html(mkt_path: Path, grid_html: str):
    """替换 mkt.html 中 #video-grid 的内容。"""
    if not mkt_path.exists():
        return
    text = mkt_path.read_text(encoding="utf-8")
    # 替换 video-grid 内部内容
    pattern = r'(<div id="video-grid"[^>]*>)(.*?)(</div>\s*</div>\s*</div>\s*</div>)'
    replacement = f'\\1\n\t\t\t\t\t{grid_html}\n\t\t\t\t\\3'
    new_text = re.sub(pattern, replacement, text, flags=re.DOTALL)
    if new_text != text:
        mkt_path.write_text(new_text, encoding="utf-8")
        print(f"[OK] {mkt_path.name} 视频嵌入已更新")


def main():
    videos = get_videos()
    bvid_map = extract_bvid_mapping()
    print(f"[INFO] 找到 {len(videos)} 个视频, {len(bvid_map)} 个 BV号映射")

    if not videos:
        print("[SKIP] 没有视频")
        return

    grid = build_video_grid(videos, bvid_map)
    update_mkt_html(MKT_EN, grid)
    update_mkt_html(MKT_ZH, grid)
    print(f"[DONE] 已更新 fengyuwang.com 视频嵌入")


if __name__ == "__main__":
    main()
