#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A线流水线 — 图片素材生成器 v2（真实照片版）

为每个脚本段落生成配图:
  优先级: Pexels API(需key) → Picsum 随机照片 → Pillow 纯色兜底
  每张图: 真实照片背景 + 半透明暗层 + 文字叠加

输出: pipeline/output/<tid>/images/ 目录下的 JPG 文件
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
LIB = BASE / "pipeline" / "lib"

# ── Pexels API key ──
PEXELS_KEY = os.environ.get("PEXELS_API_KEY", "")

# ── 中文→英文关键词映射 ──
KW_MAP = {
    "创业": "startup", "失败": "failure", "成功": "success", "钱": "money",
    "投资": "investment", "商业": "business", "科技": "technology", "数据": "data",
    "增长": "growth", "团队": "team", "竞争": "competition", "市场": "market",
    "产品": "product", "用户": "customer", "雷军": "businessman", "小米": "technology",
    "办公": "office", "城市": "city", "金融": "finance", "战略": "strategy",
    "创新": "innovation", "营销": "marketing", "需求": "demand", "算账": "calculator",
    "借力": "teamwork", "杠杆": "leverage", "务实": "practical",
}


def get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    fonts = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ]
    for fp in fonts:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def wrap_text(text: str, font, max_width: int) -> list[str]:
    lines = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        current = ""
        for ch in paragraph:
            test = current + ch
            bbox = font.getbbox(test)
            if bbox[2] - bbox[0] > max_width:
                lines.append(current)
                current = ch
            else:
                current = test
        if current:
            lines.append(current)
    return lines


def search_pexels(keyword: str) -> str | None:
    """Pexels API 搜索，返回图片 URL。"""
    if not PEXELS_KEY:
        return None
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(keyword)}&per_page=1&orientation=landscape"
    import urllib.parse
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(keyword)}&per_page=1&orientation=landscape"
    req = urllib.request.Request(url, headers={"Authorization": PEXELS_KEY})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            photos = data.get("photos", [])
            if photos:
                return photos[0]["src"]["large2x"]
    except Exception:
        pass
    return None


def _pick_query(text: str) -> str:
    """从正文挑搜图关键词：命中 KW_MAP 用英文，否则取前 15 字去标点。"""
    hits = [en for zh, en in KW_MAP.items() if zh in text]
    if hits:
        return " ".join(hits[:2])
    clean = re.sub(r"[，。！？、；：\"“”‘’（）()【】\[\]\s]", "", text)
    return clean[:15] or "business"


def download_bg(text: str, save_path: Path, index: int = 0) -> bool:
    """下载背景照片: photo_db → img_source(开源/公用实拍) → Picsum 随机兜底。"""
    # 按关键词匹配
    try:
        sys.path.insert(0, str(LIB))
        from photo_db import download_photo
        if download_photo(text, save_path, index):
            return True
    except Exception:
        pass

    # 开源实拍：Wikimedia Commons / Search King 免费图源（AGENTS 素材纪律：有开源用开源）
    # n=1 时 Wikimedia 命中即返回，不会触发 Search King 120s 兜底；失败一律落到 Picsum
    try:
        sys.path.insert(0, str(BASE / "pipeline"))
        from img_source import fetch_images
        import tempfile
        with tempfile.TemporaryDirectory(prefix="sk_") as tmp:
            items = fetch_images(_pick_query(text), Path(tmp), n=1)
            if items:
                data = Path(items[0]["file"]).read_bytes()
                if len(data) > 10000:
                    save_path.write_bytes(data)
                    return True
    except Exception:
        pass

    # 兜底: Picsum
    seed = abs(hash(text)) % 10000
    url = f"https://picsum.photos/seed/{seed}/1920/1080"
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


def create_card(title: str, body: str, accent: tuple, bg_path: Path | None = None,
                card_type: str = "quote", w=1920, h=1080) -> Image.Image:
    """创建信息卡: 真实照片背景 + 暗色遮罩 + 文字。"""
    if bg_path and bg_path.exists():
        img = Image.open(bg_path).convert("RGB").resize((w, h), Image.LANCZOS)
        # 暗色遮罩
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 160))
        img = Image.composite(
            Image.new("RGB", (w, h), (0, 0, 0)),
            img,
            overlay.split()[3]
        )
    else:
        img = Image.new("RGB", (w, h), (13, 13, 18))

    draw = ImageDraw.Draw(img)

    if card_type == "title":
        # 大标题卡
        draw.rectangle([80, h//2-120, w-80, h//2-116], fill=accent)
        font_title = get_font(72, bold=True)
        lines = wrap_text(title, font_title, w-200)
        y = h//2 - 80
        for ln in lines[:3]:
            bbox = font_title.getbbox(ln)
            tw = bbox[2] - bbox[0]
            draw.text(((w-tw)//2, y), ln, font=font_title, fill=accent)
            y += 90
        if body:
            font_sub = get_font(32)
            bbox = font_sub.getbbox(body[:40])
            sw = bbox[2] - bbox[0]
            draw.text(((w-sw)//2, y+20), body[:40], font=font_sub, fill=(180,180,190))
        draw.rectangle([80, h//2+160, w-80, h//2+164], fill=accent)

    elif card_type == "stat":
        # 数据卡
        draw.rectangle([0, 0, 80, h], fill=accent)
        font_title = get_font(48, bold=True)
        draw.text((120, 120), title[:25], font=font_title, fill=accent)
        font_stat = get_font(96, bold=True)
        # 提取数字
        nums = re.findall(r"[\d,.万亿%]+", body)
        stat_text = nums[0] if nums else body[:15]
        draw.text((120, h//2-80), stat_text, font=font_stat, fill=(255,255,255))
        font_desc = get_font(28)
        desc_lines = wrap_text(body, font_desc, w-300)
        y = h//2 + 60
        for ln in desc_lines[:4]:
            draw.text((120, y), ln, font=font_desc, fill=(160,160,170))
            y += 40

    elif card_type == "list":
        # 列表卡
        font_title = get_font(48, bold=True)
        draw.text((120, 80), title[:20], font=font_title, fill=accent)
        draw.rectangle([120, 150, 400, 154], fill=accent)
        items = [ln.strip() for ln in body.split("。") if ln.strip()]
        font_item = get_font(36)
        y = 200
        for i, item in enumerate(items[:5]):
            draw.ellipse([120, y+8, 148, y+36], fill=accent)
            font_num = get_font(22, bold=True)
            draw.text((128, y+10), str(i+1), font=font_num, fill=(13,13,18))
            item_lines = wrap_text(item, font_item, w-320)
            for ln in item_lines[:2]:
                draw.text((170, y), ln, font=font_item, fill=(255,255,255))
                y += 48
            y += 20

    elif card_type == "brand":
        # 品牌卡
        font_name = get_font(80, bold=True)
        bbox = font_name.getbbox(title)
        nw = bbox[2] - bbox[0]
        draw.text(((w-nw)//2, h//2-100), title, font=font_name, fill=accent)
        font_slogan = get_font(32)
        bbox = font_slogan.getbbox(body)
        sw = bbox[2] - bbox[0]
        draw.text(((w-sw)//2, h//2+20), body, font=font_slogan, fill=(160,160,170))
        draw.rectangle([w//2-100, h//2-20, w//2+100, h//2-16], fill=accent)

    else:  # quote
        # 引言卡
        font_quote = get_font(200, bold=True)
        draw.text((100, 60), "\u201c", font=font_quote, fill=(*accent, 60))
        font_body = get_font(44)
        lines = wrap_text(body[:300], font_body, w-300)
        y = h//2 - len(lines)*30
        for ln in lines[:6]:
            draw.text((160, y), ln, font=font_body, fill=(255,255,255))
            y += 60
        if title:
            font_src = get_font(24)
            draw.text((160, y+30), f"— {title[:30]}", font=font_src, fill=(160,160,170))
        draw.rectangle([160, h-120, w-160, h-116], fill=accent)

    return img


# ── 配色方案 ──
THEMES = [
    ((255, 215, 0), "quote"),     # 金+引言
    ((56, 189, 248), "stat"),     # 蓝+数据
    ((248, 113, 113), "list"),    # 红+列表
    ((52, 211, 153), "quote"),    # 绿+引言
    ((192, 132, 252), "stat"),    # 紫+数据
    ((251, 191, 36), "brand"),    # 暖金+品牌
]


def parse_sections(script_text: str) -> list[dict]:
    sections = []
    current = None
    for line in script_text.split("\n"):
        line = line.strip()
        if line.startswith("## "):
            if current:
                sections.append(current)
            name = line[3:].strip()
            current = {"name": name, "lines": []}
        elif current and line and not line.startswith((">", "#", "|", "---")):
            current["lines"].append(line)
    if current:
        sections.append(current)
    return sections


def generate_images(tid: str) -> list[str]:
    d = OUT / tid
    script_file = d / "script.md"
    if not script_file.exists():
        print(f"[ERR] {script_file}不存在")
        return []

    script = script_file.read_text(encoding="utf-8")
    sections = parse_sections(script)
    img_dir = d / "images"
    img_dir.mkdir(exist_ok=True)
    bg_dir = d / "images" / "_bg"
    bg_dir.mkdir(exist_ok=True)

    # 标题
    title = ""
    for ln in script.splitlines():
        if ln.startswith("# "):
            title = ln[2:].strip()
            break

    images = []
    for i, sec in enumerate(sections):
        accent, default_type = THEMES[i % len(THEMES)]
        text = "\n".join(sec["lines"])

        # 根据段落名确定卡片类型
        card_type = default_type
        for kw, ct in [("开场", "title"), ("总结", "brand"), ("第一", "stat"),
                       ("第二", "list"), ("第三", "quote")]:
            if kw in sec["name"]:
                card_type = ct
                break

        # 下载背景照片
        bg_file = bg_dir / f"bg_{i:02d}.jpg"
        if not bg_file.exists():
            print(f"  [..] 下载背景 {i+1}: {sec['name'][:15]}...")
            download_bg(text, bg_file, index=i)

        # 生成卡片
        img = create_card(
            title=sec["name"][:20],
            body=text[:300],
            accent=accent,
            bg_path=bg_file if bg_file.exists() else None,
            card_type=card_type,
        )
        fname = f"section_{i:02d}_{card_type}.jpg"
        img.save(img_dir / fname, "JPEG", quality=92)
        images.append(fname)
        print(f"  [OK] {fname} ({card_type})")

    print(f"[OK] 生成 {len(images)} 张配图 → {img_dir}")
    return images


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tid = sys.argv[1] if len(sys.argv) > 1 else "t010"
    generate_images(tid)
