#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia — 图片搜索模块

从免费图库获取与内容相关的真实照片。
优先级: Pexels API(需key) → Picsum 随机(兜底)

Pexels 免费 API: https://www.pexels.com/api/ → 注册即得 key
"""
import json
import os
import urllib.request
import urllib.parse
from pathlib import Path

# Pexels API key (免费注册: https://www.pexels.com/api/)
PEXELS_KEY = os.environ.get("PEXELS_API_KEY", "")

# 中文关键词 → 英文映射（图库只认英文）
KEYWORD_MAP = {
    "创业": "startup",
    "失败": "failure",
    "成功": "success",
    "钱": "money",
    "投资": "investment",
    "商业": "business",
    "科技": "technology",
    "数据": "data",
    "增长": "growth",
    "团队": "team",
    "竞争": "competition",
    "市场": "market",
    "产品": "product",
    "用户": "customer",
    "雷军": "businessman",
    "小米": "technology",
    "汽车": "car",
    "手机": "smartphone",
    "互联网": "internet",
    "办公": "office",
    "城市": "city",
    "金融": "finance",
    "股票": "stock",
    "分析": "analysis",
    "战略": "strategy",
    "创新": "innovation",
    "营销": "marketing",
    "品牌": "brand",
    "热点": "trending",
}


def translate_keywords(text: str) -> list[str]:
    """从中文文本提取英文关键词（用于图库搜索）。"""
    found = []
    for zh, en in KEYWORD_MAP.items():
        if zh in text:
            found.append(en)
    if not found:
        found = ["business", "finance"]
    return found[:3]


def search_pexels(keyword: str, count: int = 3) -> list[str]:
    """通过 Pexels API 搜索图片，返回图片 URL 列表。"""
    if not PEXELS_KEY:
        return []
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(keyword)}&per_page={count}&orientation=landscape"
    req = urllib.request.Request(url, headers={"Authorization": PEXELS_KEY})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [p["src"]["large"] for p in data.get("photos", [])]
    except Exception:
        return []


def download_image(url: str, save_path: Path, width: int = 1920) -> bool:
    """下载图片到本地。"""
    try:
        # Picsum 支持调整大小
        if "picsum.photos" in url:
            url = f"https://picsum.photos/seed/{hash(url) % 10000}/{width}/1080"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
            if len(data) > 10000:  # 至少 10KB
                save_path.write_bytes(data)
                return True
    except Exception:
        pass
    return False


def get_real_image(text: str, save_path: Path, width: int = 1920) -> bool:
    """获取与文本相关的真实照片。
    1. 尝试 Pexels（按关键词搜索）
    2. 兜底 Picsum（随机照片）
    """
    # 尝试 Pexels
    keywords = translate_keywords(text)
    for kw in keywords:
        urls = search_pexels(kw, count=1)
        if urls and download_image(urls[0], save_path, width):
            return True

    # 兜底: Picsum
    seed = abs(hash(text)) % 10000
    url = f"https://picsum.photos/seed/{seed}/{width}/1080"
    return download_image(url, save_path, width)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    text = sys.argv[1] if len(sys.argv) > 1 else "商业 创业"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("test_image.jpg")
    ok = get_real_image(text, out)
    print(f"{'OK' if ok else 'FAIL'}: {out} ({out.stat().st_size//1024 if out.exists() else 0}KB)")
