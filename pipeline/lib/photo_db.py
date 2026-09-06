#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia 图片库 — 按关键词匹配的商务摄影图

100% 免费，无需 API key，使用 Unsplash 直链。
每张图都是高质量商务/科技/金融摄影。
"""
import urllib.request
from pathlib import Path

# ── 按主题分类的商务摄影图（Unsplash 直链）──
PHOTO_DB = {
    # 开场/通用
    "开场": ["https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=1920&h=1080&fit=crop"],
    "总结": ["https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=1920&h=1080&fit=crop"],
    "创业": ["https://images.unsplash.com/photo-1559136555-9303baea8ebd?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1553028826-f4804a6dba3b?w=1920&h=1080&fit=crop"],
    "失败": ["https://images.unsplash.com/photo-1474631245212-32dc3c8310c6?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1543286386-713bdd548da4?w=1920&h=1080&fit=crop"],
    "成功": ["https://images.unsplash.com/photo-1553729459-afe8f2e2882d?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1920&h=1080&fit=crop"],
    "钱": ["https://images.unsplash.com/photo-1554224155-8d04cb21cd6c?w=1920&h=1080&fit=crop",
           "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1920&h=1080&fit=crop"],
    "投资": ["https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1535320903710-d993d3d77d29?w=1920&h=1080&fit=crop"],
    "商业": ["https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=1920&h=1080&fit=crop"],
    "科技": ["https://images.unsplash.com/photo-1518770660439-4636190af475?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?w=1920&h=1080&fit=crop"],
    "数据": ["https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1920&h=1080&fit=crop"],
    "增长": ["https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=1920&h=1080&fit=crop"],
    "团队": ["https://images.unsplash.com/photo-1522071820081-009f0129c71c?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1552664730-d307ca884978?w=1920&h=1080&fit=crop"],
    "竞争": ["https://images.unsplash.com/photo-1553028826-f4804a6dba3b?w=1920&h=1080&fit=crop"],
    "市场": ["https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=1920&h=1080&fit=crop"],
    "产品": ["https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=1920&h=1080&fit=crop"],
    "用户": ["https://images.unsplash.com/photo-1573497019940-1c28c88b4f3e?w=1920&h=1080&fit=crop"],
    "需求": ["https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=1920&h=1080&fit=crop"],
    "算账": ["https://images.unsplash.com/photo-1554224155-8d04cb21cd6c?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1920&h=1080&fit=crop"],
    "借力": ["https://images.unsplash.com/photo-1522071820081-009f0129c71c?w=1920&h=1080&fit=crop"],
    "杠杆": ["https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=1920&h=1080&fit=crop"],
    "务实": ["https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=1920&h=1080&fit=crop"],
    "雷军": ["https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=1920&h=1080&fit=crop"],
    "小米": ["https://images.unsplash.com/photo-1518770660439-4636190af475?w=1920&h=1080&fit=crop"],
    "手机": ["https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=1920&h=1080&fit=crop"],
    "汽车": ["https://images.unsplash.com/photo-1494976388531-d1058494cdd8?w=1920&h=1080&fit=crop"],
    "互联网": ["https://images.unsplash.com/photo-1550751827-4bd374c3f58b?w=1920&h=1080&fit=crop"],
    "办公": ["https://images.unsplash.com/photo-1497366216548-37526070297c?w=1920&h=1080&fit=crop",
             "https://images.unsplash.com/photo-1497366811353-6870744d04b2?w=1920&h=1080&fit=crop"],
    "城市": ["https://images.unsplash.com/photo-1480714378408-67cf0d13bc1b?w=1920&h=1080&fit=crop"],
    "金融": ["https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1920&h=1080&fit=crop"],
    "股票": ["https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1920&h=1080&fit=crop"],
    "战略": ["https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=1920&h=1080&fit=crop"],
    "创新": ["https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=1920&h=1080&fit=crop"],
    "营销": ["https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1920&h=1080&fit=crop"],
    "分析": ["https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=1920&h=1080&fit=crop"],
}

# 兜底图
FALLBACK = "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=1920&h=1080&fit=crop"


def find_photo(text: str, index: int = 0) -> str | None:
    """按文本关键词匹配照片，index 保证每段不同图。"""
    for keyword, urls in PHOTO_DB.items():
        if keyword in text:
            return urls[index % len(urls)]
    return FALLBACK


def download_photo(text: str, save_path: Path, index: int = 0) -> bool:
    """下载与文本相关的照片。"""
    url = find_photo(text, index)
    if not url:
        return False
        return False
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
            if len(data) > 10000:
                save_path.write_bytes(data)
                return True
    except Exception:
        pass
    return False
