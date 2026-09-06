#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia — Pexels 视频素材搜索器

按关键词搜索免费视频片段（B-roll），下载用于视频合成。
Pexels API: 每小时 200 次免费请求，无需付费。

环境变量: PEXELS_API_KEY (免费注册: https://www.pexels.com/api/)
"""
import json
import os
import urllib.request
import urllib.parse
from pathlib import Path

PEXELS_KEY = os.environ.get("PEXELS_API_KEY", "")

# 中文→英文关键词
KW_MAP = {
    "创业": "startup office", "失败": "failure", "成功": "success",
    "钱": "money cash", "投资": "stock market", "商业": "business meeting",
    "科技": "technology coding", "数据": "data visualization",
    "增长": "growth chart", "团队": "team collaboration",
    "竞争": "competition", "市场": "market analysis",
    "产品": "product design", "用户": "customer",
    "算账": "calculator finance", "借力": "teamwork",
    "杠杆": "leverage", "务实": "practical work",
    "需求": "demand", "城市": "city skyline",
    "金融": "finance trading", "股票": "stock chart",
    "战略": "strategy planning", "创新": "innovation",
    "营销": "marketing", "分析": "analysis",
    "互联网": "internet technology", "办公": "office workspace",
}


def translate_keywords(text: str) -> list[str]:
    found = []
    for zh, en in KW_MAP.items():
        if zh in text:
            found.append(en)
    if not found:
        found = ["business office"]
    return found[:3]


def search_videos(keyword: str, count: int = 3, min_duration: int = 5, max_duration: int = 30) -> list[dict]:
    """搜索 Pexels 视频。返回 [{id, url, width, height, duration, preview}]"""
    if not PEXELS_KEY:
        return []
    params = urllib.parse.urlencode({
        "query": keyword,
        "per_page": count,
        "orientation": "landscape",
        "size": "medium",
    })
    url = f"https://api.pexels.com/videos/search?{params}"
    req = urllib.request.Request(url, headers={"Authorization": PEXELS_KEY})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = []
            for v in data.get("videos", []):
                dur = v.get("duration", 0)
                if dur < min_duration or dur > max_duration:
                    continue
                # 选 HD 视频文件
                files = v.get("video_files", [])
                hd = [f for f in files if f.get("width", 0) >= 1280 and f.get("file_type") == "video/mp4"]
                if not hd:
                    hd = files
                if hd:
                    best = min(hd, key=lambda f: f.get("width", 9999))
                    results.append({
                        "id": v["id"],
                        "url": best["link"],
                        "width": best.get("width", 0),
                        "height": best.get("height", 0),
                        "duration": dur,
                        "preview": v.get("image", ""),
                    })
            return results
    except Exception as e:
        print(f"  [WARN] Pexels search failed: {e}")
        return []


def download_video(url: str, save_path: Path, max_size_mb: int = 50) -> bool:
    """下载视频片段。"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
            if len(data) < 100000:
                return False
            if len(data) > max_size_mb * 1024 * 1024:
                return False
            save_path.write_bytes(data)
            return True
    except Exception:
        return False


def get_videos_for_text(text: str, save_dir: Path, count: int = 3) -> list[Path]:
    """按文本关键词搜索并下载视频片段。"""
    save_dir.mkdir(parents=True, exist_ok=True)
    keywords = translate_keywords(text)
    downloaded = []
    for kw in keywords:
        videos = search_videos(kw, count=1)
        for v in videos:
            fname = f"clip_{v['id']}.mp4"
            fpath = save_dir / fname
            if fpath.exists():
                downloaded.append(fpath)
                continue
            if download_video(v["url"], fpath):
                downloaded.append(fpath)
                print(f"    ✅ {fname} ({v['duration']}s, {v['width']}x{v['height']})")
                break  # 每个关键词只下一个
    return downloaded
