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
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.tid_map import parse_queue_tid_bv_map

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "pipeline" / "output"


def find_web_root() -> Path | None:
    """自动定位 fengyuwang_com 网站目录（去硬编码）。

    优先级：环境变量 FENGYU_WEB_ROOT > 仓库并列目录 > D盘 > C盘。
    本机实测在 ~/fengyuwang_com，旧代码写死 C 盘就是空跑根因。
    """
    candidates = []
    env = os.environ.get("FENGYU_WEB_ROOT", "").strip()
    if env:
        candidates.append(Path(env))
    candidates += [
        BASE.parent / "fengyuwang_com",
        Path("~/fengyuwang_com"),
        Path(r"~/fengyuwang_com"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


_WEB_ROOT = find_web_root()
MKT_EN = (_WEB_ROOT / "en" / "mkt.html") if _WEB_ROOT else Path("WEB_ROOT_NOT_FOUND/en/mkt.html")
MKT_ZH = (_WEB_ROOT / "zh-cn" / "mkt.html") if _WEB_ROOT else Path("WEB_ROOT_NOT_FOUND/zh-cn/mkt.html")

# B站 BV 号映射（pipeline output tid → bilibili BV号）
# 从 content/queue/README.md 提取
QUEUE_README = BASE / "content" / "queue" / "README.md"


def extract_bvid_mapping() -> dict[str, str]:
    """提取 tid → BV号 映射（§E：唯一来源 queue README 的 A-(t\\d+) 标记）。

    旧来源1（bilibili_stats.json 首个 BV 轮配）已弃用——它把首个 tid 配
    首个 BV，纯轮配错位。映射不上的 tid 返回空占位，绝不轮配（宁缺毋错）。
    """
    return parse_queue_tid_bv_map(QUEUE_README)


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
