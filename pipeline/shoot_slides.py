#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 guizang-ppt deck (ppt/index.html) 逐页截图，供两类用途:
  cards/slides/slide_XX.png        1920x1080 完整页（浏览/封面用）
  cards/slides/video/slide_XX.png  1920x950 视频专用（下部留 130px 字幕带，不压幻灯内容）
另: shoot_layers() 场景化分层截图——
  cards/slides/layers/base_XX.png          页面底图（隐藏所有 [data-anim] 入场元素）
  cards/slides/layers/ly{i}_{k}.png        每个入场元素的透明 PNG（真彩色, 元素级）
  cards/slides/layers/manifest.json        各层坐标, composition 据此重放入场动画
截图隐藏 #nav/#hint 等 UI，低功耗模式取静态终态。

用法: python pipeline/shoot_slides.py <项目目录名>
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = Path(__file__).resolve().parent.parent

HIDE_UI = """
window.__lowPowerMode=true;document.body.classList.add('low-power');
const h=document.getElementById('hint'); if(h) h.style.display='none';
"""

# 元素级隔离: 除目标链外全部隐藏, 页面底色透明 → 元素截图可得真透明 PNG
ISO_STYLE = """
html,body{background:transparent!important}
#deck .slide, .slide .canvas-card, .split-half > .half{background:transparent!important}
"""

ISO_JS = """
(arg) => {
  const slideIdx = arg[0], elIdx = arg[1];
  const slide = document.querySelectorAll('#deck .slide')[slideIdx];
  const els = [...slide.querySelectorAll('[data-anim]')];
  const target = els[elIdx];
  // 全部隐藏
  slide.querySelectorAll('*').forEach(n => n.style.visibility = 'hidden');
  // 目标及其祖先、目标的后代链恢复可见
  let n = target;
  while (n && n !== document.body) { n.style.visibility = 'visible'; n = n.parentElement; }
  target.querySelectorAll('*').forEach(c => c.style.visibility = 'visible');
  return null;
}
"""

HIDE_ANIM_JS = """
(slideIdx) => {
  const slide = document.querySelectorAll('#deck .slide')[slideIdx];
  slide.querySelectorAll('[data-anim]').forEach(n => n.style.visibility = 'hidden');
  return null;
}
"""

UNHIDE_JS = """
(slideIdx) => {
  const slide = document.querySelectorAll('#deck .slide')[slideIdx];
  slide.querySelectorAll('*').forEach(n => n.style.visibility = '');
  return null;
}
"""


def _launch(p):
    for chan in ("msedge", "chrome"):
        try:
            return p.chromium.launch(channel=chan, headless=True)
        except Exception:
            continue
    return p.chromium.launch(headless=True)


def shoot(ppt: Path, out: Path, w: int, h: int) -> int:
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = _launch(p)
        page = browser.new_page(viewport={"width": w, "height": h})
        page.goto((ppt / "index.html").as_uri())
        page.wait_for_timeout(2500)
        page.evaluate(HIDE_UI)
        n = page.eval_on_selector_all("#deck .slide", "els=>els.length")
        for i in range(n):
            page.click(f'#nav .dot[data-i="{i}"]')
            page.wait_for_timeout(900)
            page.evaluate(
                "document.getElementById('nav').style.display='none';"
                "const h=document.getElementById('hint');if(h)h.style.display='none';")
            page.wait_for_timeout(120)
            f = out / f"slide_{i:02d}.png"
            page.screenshot(path=str(f))
            page.evaluate(
                "document.getElementById('nav').style.display='';"
                "const h2=document.getElementById('hint');if(h2)h2.style.display='';")
            print(f"[OK] {f.relative_to(out.parent.parent.parent)} ({f.stat().st_size//1024} KB)")
        browser.close()
        return n


def shoot_layers(ppt: Path, out: Path, w: int, h: int) -> dict:
    """场景化分层截图: 底图 + 每个入场元素透明 PNG + 坐标清单。"""
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"viewport": [w, h], "slides": []}
    with sync_playwright() as p:
        browser = _launch(p)
        page = browser.new_page(viewport={"width": w, "height": h})
        page.goto((ppt / "index.html").as_uri())
        page.wait_for_timeout(2500)
        page.evaluate(HIDE_UI)
        # 元素隔离样式默认失效(media='not all'), 只在拍透明元素层时打开, 底图不受影响
        iso = page.add_style_tag(content=ISO_STYLE)
        iso.evaluate("el=>el.media='not all'")
        n = page.eval_on_selector_all("#deck .slide", "els=>els.length")
        for i in range(n):
            page.click(f'#nav .dot[data-i="{i}"]')
            page.wait_for_timeout(900)
            page.evaluate(
                "document.getElementById('nav').style.display='none';"
                "const h=document.getElementById('hint');if(h)h.style.display='none';")
            page.wait_for_timeout(120)
            n_anim = page.evaluate(
                "(i)=>document.querySelectorAll('#deck .slide')[i].querySelectorAll('[data-anim]').length", i)
            entry = {"idx": i, "base": f"base_{i:02d}.png", "layers": []}
            # 底图: 隐藏所有入场元素(背景保持正常)
            page.evaluate(HIDE_ANIM_JS, i)
            bf = out / entry["base"]
            page.screenshot(path=str(bf))
            # 开透明隔离 → 逐元素透明截图 → 关掉
            iso.evaluate("el=>el.media='all'")
            for k in range(n_anim):
                page.evaluate(ISO_JS, [i, k])
                box = page.evaluate(
                    """(arg)=>{const s=document.querySelectorAll('#deck .slide')[arg[0]];
                       const e=s.querySelectorAll('[data-anim]')[arg[1]];
                       const r=e.getBoundingClientRect();
                       return {x:r.x,y:r.y,width:r.width,height:r.height};}""", [i, k])
                # 裁剪到视口内, 防大字溢出时 clip 越界崩溃
                bx, by = max(box["x"], 0), max(box["y"], 0)
                bw = min(box["x"] + box["width"], w) - bx
                bh = min(box["y"] + box["height"], h) - by
                if bw <= 2 or bh <= 2:
                    print(f"[WARN] slide_{i:02d} 层{k} 完全在视口外, 跳过")
                    continue
                box = {"x": bx, "y": by, "width": bw, "height": bh}
                lf = out / f"ly{i:02d}_{k:02d}.png"
                page.screenshot(path=str(lf), clip=box, omit_background=True)
                entry["layers"].append({"file": lf.name, **{kk: round(vv) for kk, vv in box.items()}})
            page.evaluate(UNHIDE_JS, i)
            iso.evaluate("el=>el.media='not all'")
            page.evaluate(
                "document.getElementById('nav').style.display='';"
                "const h2=document.getElementById('hint');if(h2)h2.style.display='';")
            manifest["slides"].append(entry)
            print(f"[OK] slide_{i:02d} 底图 + {n_anim} 层入场元素")
        browser.close()
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    proj = Path(name) if Path(name).is_absolute() else BASE / "projects" / name
    ppt = proj / "ppt"
    n = shoot(ppt, proj / "cards" / "slides", 1920, 1080)
    n2 = shoot(ppt, proj / "cards" / "slides" / "video", 1920, 950)
    n3 = shoot_layers(ppt, proj / "cards" / "slides" / "layers", 1920, 950)
    print(f"[DONE] 完整页 {n} + 视频页 {n2} + 分层页 {len(n3['slides'])} → {proj/'cards'/'slides'}")
