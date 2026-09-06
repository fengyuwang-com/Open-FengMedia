#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""poster.py — 项目制海报阶段（v9 策划⑤）
海报 = 单页 deck：瑞士风安全橙，文案自动取 标题 + 封面词 + 首节卡句。
一版 HTML 用 vmin 缩放，三尺寸连拍：16:9 / 9:16 / 1:1 → projects/<项目>/poster/
继承 cover-gen 的思想（文案→HTML→Playwright 截图），设计语言归入 fengmedia-ppt。
"""
import shutil
from pathlib import Path

SIZES = [("cover_16x9", 1920, 1080), ("cover_9x16", 1080, 1920), ("cover_1x1", 1080, 1080)]


def _pick_sub(script: dict) -> str:
    """副题：第一节 > 卡: 优先，否则开场第一个完整句（≤34字，硬截会断半句）。"""
    for sec in script["sections"]:
        if sec.get("卡"):
            return sec["卡"]
    for sec in script["sections"]:
        if sec["lines"]:
            from make_project import split_sentences
            sents = split_sentences("".join(sec["lines"]))
            if sents:
                return sents[0]
    return ""


def build_html(script: dict) -> str:
    title = script["title"]
    word = script.get("cover_word") or ""
    sub = _pick_sub(script)
    return ("""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  :root{--k:1}
  html,body{width:100vw;height:100vh;overflow:hidden;background:#fafaf8;color:#0a0a0a;
    font-family:"Microsoft YaHei","PingFang SC",sans-serif;display:flex}
  .frame{position:relative;flex:1;display:flex;flex-direction:column;
    padding:6vmin 6vmin 5vmin;overflow:hidden}
  .dots{position:absolute;right:0;top:0;width:38vmin;height:38vmin;opacity:.18;
    background-image:radial-gradient(#0a0a0a 1px,transparent 1px);background-size:12px 12px}
  .chrome{display:flex;justify-content:space-between;font-size:calc(3.4vmin*var(--k));letter-spacing:.3em;
    color:#737373;text-transform:uppercase}
  .badge{display:inline-block;align-self:flex-start;margin-top:calc(6vmin*var(--k));background:#FF6B35;color:#fff;
    font-size:calc(4.6vmin*var(--k));font-weight:700;letter-spacing:.14em;padding:calc(1.4vmin*var(--k)) calc(3vmin*var(--k))}
  h1{margin-top:calc(4vmin*var(--k));font-weight:200;font-size:calc(15vmin*var(--k));line-height:1.08;letter-spacing:-.02em;
    flex:1;display:flex;align-items:center}
  h1 em{font-style:normal;color:#FF6B35}
  .sub{border-top:1px solid #e0e0e0;padding-top:calc(2.6vmin*var(--k));font-size:calc(4.4vmin*var(--k));line-height:1.5;
    color:#525252;max-width:80vw}
  .foot{margin-top:calc(3vmin*var(--k));display:flex;justify-content:space-between;align-items:end;
    font-size:calc(3.4vmin*var(--k));color:#737373;letter-spacing:.14em}
  .foot b{color:#0a0a0a;font-size:calc(3.8vmin*var(--k))}
  .end{color:#FF6B35;font-weight:700}
</style></head>
<body><div class="frame">
  <span class="dots"></span>
  <div class="chrome"><span>丰林 ｜ 判断力值钱</span><span>判断力系列</span></div>
  <div class="badge">__WORD__</div>
  <h1>__TITLE__</h1>
  <div class="sub">__SUB__</div>
  <div class="foot"><b>丰林 ｜ 判断力值钱</b><span class="end">END</span></div>
</div>
<script>
  // 测距防裁字：内容超高就整体缩字号，绝不裁底部签名
  (function () {
    var f = document.querySelector('.frame'), k = 1;
    while (f.scrollHeight > f.clientHeight + 2 && k > 0.35) {
      k -= 0.05;
      document.documentElement.style.setProperty('--k', k);
    }
  })();
</script>
</body></html>"""
        .replace("__WORD__", word)
        .replace("__TITLE__", title)
        .replace("__SUB__", sub))


def generate(proj: Path, script: dict, out_root: Path | None = None):
    """三尺寸连拍 → poster/（png 给网页预览，jpg 给平台上传）。"""
    from playwright.sync_api import sync_playwright
    out = (out_root or proj / "poster")
    out.mkdir(exist_ok=True)
    html = build_html(script)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, w, h in SIZES:
            page = browser.new_page(viewport={"width": w, "height": h})
            page.set_content(html)
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / f"{name}.png"))
            page.screenshot(path=str(out / f"{name}.jpg"), type="jpeg", quality=92)
            page.close()
            print(f"[OK] poster/{name} ({w}x{h})")
        browser.close()
    return out


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from make_project import parse_script, PROJECTS
    p = PROJECTS / sys.argv[1]
    generate(p, parse_script(p))
