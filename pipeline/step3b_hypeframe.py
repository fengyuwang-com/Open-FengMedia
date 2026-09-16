#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia — HyperFrames 动效合成器 v4（分层版）

分层原则（用户确认）:
  · 背景层 = 真实照片 (images/_bg/bg_XX.jpg, 不含文字)
  · 标题层 = 动态文字 (每段只出现一次, 不重复)
  · 字幕层 = 逐句 karaoke 浮现 (从正文断句, 平铺在本段时间轴)

HyperFrames 的正确定位: 在真实素材上渲染动效文字/字幕/转场图层,
而非自己生成画面。所以图片就不要烧字, 字全部交给动态层。

输出: tools/vids/index.html (根 composition)
渲染: cd tools/vids && npx hyperframes render
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.subs import split_smart

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
VIDS = BASE / "tools" / "vids"
IMAGES_DST = VIDS / "images"


def get_duration(voice: Path) -> float:
    probe = subprocess.run(
        ["ffmpeg", "-i", str(voice), "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", probe.stderr)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return 60.0


def parse_sections(script: str) -> list[dict]:
    """解析 ## 分段；每段带 kind：talk（数字人出镜）/ aivideo（AI 生成视频）/ ppt（默认）。

    标记法：在段首行写 `> kind: talk` 或正文行 `[talk]` 前缀即切换本段 kind；
    不写标记一律 ppt——老脚本零改动可跑，B 线/生视频接上后按 kind 分流渲染。
    """
    secs = []
    cur = None
    for ln in script.splitlines():
        s = ln.strip()
        if s.startswith("## "):
            if cur:
                secs.append(cur)
            cur = {"name": s[3:], "lines": [], "kind": "ppt"}
        elif cur and s.startswith("> kind:"):
            kind = s.split(":", 1)[1].strip().lower()
            if kind in ("talk", "aivideo", "ppt"):
                cur["kind"] = kind
        elif cur and s and not s.startswith(("#", ">", "|", "---")):
            if s.startswith(("[talk]", "[aivideo]", "[ppt]")):
                cur["kind"] = s[1:s.index("]")]
                s = s[s.index("]") + 1:].strip()
                if not s:
                    continue
            cur["lines"].append(s)
    if cur:
        secs.append(cur)
    return secs


def split_sentences(text: str) -> list[str]:
    """断句走公共库：清洗 emoji/控制符，长句二次切分（≤22字）。"""
    return split_smart(text)


COLORS = ["#FFD700", "#38BDF8", "#F87171", "#34D399", "#C084FC", "#FBBF24"]


def build_html(tid: str, title: str, sections: list[dict], duration: float,
               img_dir: Path) -> str:
    n = len(sections)
    per = duration / n if n else duration

    tl_js = []
    clips_html = []

    for i, sec in enumerate(sections):
        start = i * per
        dur = per
        color = COLORS[i % len(COLORS)]
        name = sec["name"][:22].replace("'", "\\'").replace('"', '\\"')
        kind = sec.get("kind", "ppt")

        # 背景：优先用 step1b 下载的纯背景图 (images/_bg/bg_XX.jpg, 不含文字)
        # 找不到再退化到叠了字的 section_XX 卡, 最后纯色渐变
        # talk/aivideo 段：PPT 背景只做垫底占位，等数字人底板/生视频接上后按
        # kind_manifest.json 的起止时间替换本段画面，字幕轨时间轴不变。
        bg_dir = img_dir / "_bg"
        bg_imgs = list(bg_dir.glob(f"bg_{i:02d}_*.jpg")) if bg_dir.exists() else []
        if bg_imgs:
            img_rel = f"images/_bg/{bg_imgs[0].name}"
        else:
            sec_imgs = list(img_dir.glob(f"section_{i:02d}_*.jpg"))
            img_rel = f"images/{sec_imgs[0].name}" if sec_imgs else ""

        if img_rel:
            bg = (f'<div class="bg" style="position:absolute;inset:0;'
                  f'background-image:url(\'{img_rel}\');background-size:cover;'
                  f'background-position:center;filter:brightness(0.42)"></div>')
        else:
            bg = (f'<div class="bg" style="position:absolute;inset:0;'
                  f'background:linear-gradient(135deg,#1e293b,#0f172a)"></div>')

        # 逐句字幕（karaoke 式，平铺在本段中段时间轴）
        sentences = split_sentences(" ".join(sec["lines"]))
        sub_start = start + dur * 0.22
        sub_end = start + dur * 0.92
        sub_span = (sub_end - sub_start) / max(len(sentences), 1)
        subs_html = []
        for j, sent in enumerate(sentences[:6]):
            sjt = sent[:60].replace("'", "\\'").replace('"', '\\"')
            sid = f"sub{i}_{j}"
            sd = sub_start + j * sub_span
            subs_html.append(
                f'<div id="{sid}" class="sub" style="position:absolute;left:0;right:0;bottom:130px;'
                f'text-align:center;padding:0 160px;font-size:42px;font-weight:600;color:#fff;'
                f'text-shadow:0 2px 10px rgba(0,0,0,0.95);line-height:1.5;opacity:0">{sjt}</div>'
            )
            # 字幕逐句浮现 + 停留 + 淡出
            tl_js.append(
                f"    tl.fromTo('#{sid}', {{opacity:0,y:24}}, {{opacity:1,y:0,duration:0.35,ease:'power2.out'}}, {sd:.2f});\n"
                f"    tl.to('#{sid}', {{opacity:0,duration:0.3}}, {sd + sub_span - 0.3:.2f});"
            )

        # clip: 背景 + 顶部标题(动态层) + 底部逐句字幕(动态层)
        # data-kind 给后期替换用：talk/aivideo 段按 kind_manifest.json 起止时间换画面
        clips_html.append(f'''
    <div id="clip{i}" class="clip" data-kind="{kind}" data-start="{start:.2f}" data-duration="{dur:.2f}" data-track-index="{i + 1}"
         style="position:absolute;inset:0">
      {bg}
      <div style="position:absolute;top:80px;left:0;right:0;text-align:center;padding:0 100px">
        <div class="ttl" style="display:inline-block;font-size:62px;font-weight:800;color:{color};'
        f'text-shadow:0 3px 12px rgba(0,0,0,0.9);padding-bottom:14px;border-bottom:5px solid {color}">{name}</div>
      </div>
      {''.join(subs_html)}
    </div>''')

        # GSAP 动画
        s = f"{start:.2f}"
        e = f"{start + dur - 0.3:.2f}"
        d2 = f"{dur:.2f}"
        c = f"clip{i}"
        tl_js.append(
            f"    tl.fromTo('#{c}', {{opacity:0}}, {{opacity:1,duration:0.4,ease:'power2.out'}}, {s});\n"
            f"    tl.fromTo('#{c} .ttl', {{y:-50,scale:0.7,opacity:0}}, {{y:0,scale:1,opacity:1,duration:0.6,ease:'back.out(1.7)'}}, {s});\n"
            f"    tl.fromTo('#{c} .bg', {{scale:1.08}}, {{scale:1.18,duration:{d2},ease:'none'}}, {s});\n"
            f"    tl.fromTo('#{c} .sub', {{opacity:0}}, {{opacity:1,duration:0.3}}, {sub_start:.2f});\n"
            f"    tl.to('#{c} .ttl', {{opacity:0,duration:0.3}}, {e});"
        )

    tl_code = "\n".join(tl_js)
    clips_code = "\n".join(clips_html)

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=1920,height=1080">
<title>{title}</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ margin:0; padding:0; width:1920px; height:1080px; overflow:hidden; background:#000;
    font-family:'Microsoft YaHei','Noto Sans SC',sans-serif; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="{tid}" data-width="1920" data-height="1080" data-duration="{duration:.1f}"
     style="position:absolute;inset:0;width:1920px;height:1080px">
{clips_code}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{tl_code}
window.__timelines['{tid}'] = tl;
</script>
</body>
</html>'''


def generate_and_render(tid: str) -> Path | None:
    """生成根 composition (tools/vids/index.html) 并渲染为 MP4。"""
    d = OUT / tid
    script = (d / "script.md").read_text(encoding="utf-8")
    voice = d / "voice.mp3"
    if not voice.exists():
        print("[ERR] voice.mp3 不存在，先跑 step2_tts.py")
        return None
    # 无图就报错，不静默降级（2026-09：有图是硬要求）
    imgs = list((d / "images").glob("*.jpg")) if (d / "images").exists() else []
    if not imgs:
        print("[ERR] images/ 为空，先跑 step1b_images.py 再渲染")
        return None

    duration = get_duration(voice)
    sections = parse_sections(script)
    title = ""
    for ln in script.splitlines():
        if ln.startswith("# "):
            title = ln[2:].strip()
            break

    print(f"[INFO] {len(sections)} 段, {duration:.0f}s, {title[:30]}")

    html = build_html(tid, title, sections, duration, d / "images")

    # kind 替换清单：talk/aivideo 段起止时间，后期按此替换画面（字幕轨不动）
    n = len(sections)
    per = duration / n if n else duration
    manifest = [
        {"index": i, "name": sec["name"], "kind": sec.get("kind", "ppt"),
         "start": round(i * per, 2), "end": round((i + 1) * per, 2)}
        for i, sec in enumerate(sections)
    ]
    (d / "kind_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    n_special = sum(1 for m in manifest if m["kind"] != "ppt")
    print(f"[INFO] kind_manifest.json: {n_special} 段待替换(talk/aivideo)")

    # 写到 HyperFrames 根 composition (render 默认渲染它)
    (VIDS / "index.html").write_text(html, encoding="utf-8")

    # 复制图片到 tools/vids/images/ (含 _bg 纯背景)
    if IMAGES_DST.exists():
        shutil.rmtree(IMAGES_DST)
    img_src = d / "images"
    if img_src.exists():
        shutil.copytree(img_src, IMAGES_DST)

    print(f"[OK] Composition → {VIDS / 'index.html'}")

    # 渲染
    print(f"[..] HyperFrames render...")
    r = subprocess.run(
        "npx hyperframes@0.7.40 render",
        cwd=str(VIDS),
        shell=True,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=600,
    )
    if r.returncode != 0:
        print(f"[ERR] 渲染失败: {r.stderr[-400:]}")
        return None

    renders = sorted((VIDS / "renders").glob("*.mp4"),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    if not renders:
        print("[ERR] 找不到渲染输出")
        return None

    raw_mp4 = renders[0]
    final = d / "final_hypeframes.mp4"
    cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_mp4),
        "-i", str(voice),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        str(final),
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=90)
    if r.returncode == 0 and final.exists():
        mb = final.stat().st_size / 1024 / 1024
        print(f"[OK] HyperFrames 成片: {final} ({mb:.1f} MB)")
        return final
    else:
        shutil.copy2(raw_mp4, final)
        print(f"[OK] HyperFrames 成片（无音频）: {final}")
        return final


if __name__ == "__main__":
    tid = sys.argv[1] if len(sys.argv) > 1 else "t010"
    generate_and_render(tid)
