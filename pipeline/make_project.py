#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia 项目制视频工厂 v2（2026-09-05 视频专项第二轮）

一个视频 = 一个项目文件夹，所有家当都在里面：
  文案.md / cards/(封面+背景) / ppt/PPT.pptx / audio/(voice.mp3+subs.srt)
  / final.mp4 / qa/(抽帧+评审报告)

v2 修复（用户实测反馈）:
  1. 字幕整句化: 只在句号/问号/分号断句, 长句才在逗号等节点分组, 永不硬切
     （v1 的 split_smart ≤22字 在无标点窗口硬切, 出现"随便断"）
  2. 真 PPT 内容卡: 每段带 claim + ≤3 个卡点, 视频里动画进场;
     同时生成可编辑 ppt/PPT.pptx（python-pptx, 微软雅黑, 同一套视觉 token）
  3. 配图不再乱配: 默认用"设计背景"(墨底渐变+巨型水印字),
     只有文案里显式 > 图: 关键词 才去找照片 —— 宁可没有, 不要错配
  4. 人设评审: 按 docs/01-人设/*.md 的规则逐条检查文案
     （红线/报告体黑名单/钩子/类比≤claim/出处）, 报告落 qa/review.md
  继承 v1: edge-tts WordBoundary 词级时间戳 → 字幕真对齐; 深色底+品牌橙

文案.md 段内元数据（都是 > 开头, 不进口播）:
  > 卡: 一句话论点   > 卡点: 点1；点2；点3   > 水印: 单字   > 图: photo_db关键词

用法:
  python pipeline/make_project.py <项目目录名> tts|cards|pptx|render|review|all
项目目录: projects/ 下的名字（可带中文）, 也可传绝对路径。
"""
import asyncio
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "pipeline"))
sys.path.insert(0, str(BASE / "pipeline" / "lib"))

PROJECTS = BASE / "projects"
VIDS = BASE / "tools" / "vids"

VOICE = "zh-CN-XiaoxiaoNeural"   # 晓晓
RATE = "+8%"
ACCENT = (255, 138, 0)           # 品牌橙
ACCENT_HEX = "#FF8A00"
INK = (10, 13, 20)               # 底色
W, H = 1920, 1080

# 字幕峰值词表: 每句字幕命中第一个词 → 橙色 accent + pop（embedded-captions rail 模型参考）
ACCENT_WORDS = [
    "博弈论", "网络价值", "理性", "样本量", "信任", "经济学", "空白",
    "前景理论", "参考点", "多巴胺", "差值", "预期", "惊喜",
    "大实验", "实验", "糊涂", "兜底", "吃亏", "模型", "最优", "补课",
]
SFX_DIR = BASE / "pipeline" / "sfx"   # 音效库（源自 skills/media-use, 全代码铁律入库）


def accent_html(text: str) -> str:
    """给字幕文本包峰值词: 命中词表第一个 → <span class="pk">词</span>。"""
    best = None
    for wd in ACCENT_WORDS:
        pos = text.find(wd)
        if pos >= 0 and (best is None or pos < best[0]):
            best = (pos, wd)
    if not best:
        return text
    pos, wd = best
    return (text[:pos] + f'<span class="pk">{wd}</span>'
            + text[pos + len(wd):])


# ─────────────────────────── 文案解析 ───────────────────────────

def parse_script(proj: Path) -> dict:
    text = (proj / "文案.md").read_text(encoding="utf-8")
    title, cover_word, source = "", "", ""
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("# ") and not title:
            title = s[2:].strip()
        elif s.startswith("> 封面词:"):
            cover_word = s.replace("> 封面词:", "").strip()
        elif s.startswith("> 来源:"):
            source = s.replace("> 来源:", "").strip()
    sections, cur = [], None
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("## "):
            if cur:
                sections.append(cur)
            head = s[3:]
            screen, _, name = head.partition("|")
            cur = {"screen": screen.strip(), "name": name.strip() or screen.strip(),
                   "lines": [], "卡": "", "卡点": [], "水印": "", "图": ""}
        elif cur and s.startswith("> 卡:"):
            cur["卡"] = s.replace("> 卡:", "").strip()
        elif cur and s.startswith("> 卡点:"):
            cur["卡点"] = [x.strip() for x in
                           s.replace("> 卡点:", "").split("；") if x.strip()]
        elif cur and s.startswith("> 水印:"):
            cur["水印"] = s.replace("> 水印:", "").strip()
        elif cur and s.startswith("> 图:"):
            cur["图"] = s.replace("> 图:", "").strip()
        elif cur and s and not s.startswith(("#", ">", "|", "```", "---")):
            cur["lines"].append(s)
    if cur:
        sections.append(cur)
    return {"title": title, "cover_word": cover_word, "source": source,
            "sections": sections}


# ─────────────────────────── 整句断句（字幕不乱断） ───────────────────────────

_SENT_MAJOR = re.compile(r"[^。！？!?；;]+[。！？!?；;]?")
_SENT_MINOR = re.compile(r"[^，,、：:]+[，,、：:]?")


def split_sentences(text: str, soft_cap: int = 34) -> list[str]:
    """字幕断句: 一句话一条（句号/问号/分号才结束）。
    超过 soft_cap 的长句才在逗号/顿号/冒号处分组成Clause组,
    每条 sub 一定结束在真实标点上 —— 永不硬切。"""
    text = re.sub(r"\s+", "", text)
    out = []
    for m in _SENT_MAJOR.findall(text):
        m = m.strip()
        if not m:
            continue
        if len(m) <= soft_cap:
            out.append(m)
            continue
        buf = ""
        for c in _SENT_MINOR.findall(m):
            c = c.strip()
            if not c:
                continue
            if buf and len(buf) + len(c) > soft_cap:
                out.append(buf)
                buf = c
            else:
                buf += c
        if buf:
            out.append(buf)
    return out


# ─────────────────────────── TTS（真实时间轴） ───────────────────────────

def ffprobe_dur(f: Path) -> float:
    r = subprocess.run(["ffmpeg", "-i", str(f), "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        raise RuntimeError(f"ffprobe 失败: {f}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


async def synth_words(text: str, mp3: Path, rate: str = RATE, pitch: str = "+0Hz"):
    """合成一段文本, 返回 (词级时间戳列表) 时间单位=秒(相对本段)。"""
    import edge_tts
    com = edge_tts.Communicate(text, VOICE, rate=rate, pitch=pitch,
                               boundary="WordBoundary")
    buf = b""
    words = []
    async for ev in com.stream():
        if ev["type"] == "audio":
            buf += ev["data"]
        elif ev["type"] == "WordBoundary":
            words.append({"s": ev["offset"] / 1e7,
                          "e": (ev["offset"] + ev["duration"]) / 1e7,
                          "t": ev["text"]})
    mp3.write_bytes(buf)
    return words


_SENT_GAP = 0.28   # 句间静音: 打断机器匀速韵律（_voice_lab B 方案, 2026-09-06 定档）
_TTS_RATE = 24000  # edge-tts 采样率 (24kHz mono s16le)


def _trim_tail(pcm: bytes, keep_s: float = 0.12, thr: int = 500) -> bytes:
    """截掉 PCM 尾部静音（edge-tts 每段自带 ~0.6s），保留 speak 结束后 keep_s 秒。"""
    step = 2  # s16le
    n = len(pcm) // step
    last = n - 1
    for i in range(n - 1, -1, -1):
        s = int.from_bytes(pcm[i * step:i * step + step], "little", signed=True)
        if abs(s) > thr:
            last = i
            break
    end = min(n, last + int(_TTS_RATE * keep_s))
    return pcm[:end * step]


async def synth_section(sentences: list[str], workdir: Path, tag: str):
    """逐句合成 + 随机变参（去 AI 感）: 语速 +10~19%、音高 ±3-4Hz、句间 0.28s。
    全链 WAV 精确计时（mp3 头时长有编码器延迟误差, 54 句累计漂移数秒, 是字幕
    与语音错位的根因）, 返回 (PCM s16le mono 24k 字节, 全段词级时间戳, 总时长)。"""
    import random
    import wave
    sil = b"\x00" * int(_TTS_RATE * _SENT_GAP) * 2
    chunks, words, tcur = [], [], 0.0
    spoken = 0
    for j, sent in enumerate(sentences):
        if not _STRIP_PUNC.sub("", sent):
            continue
        spoken += 1
        rate = f"+{10 + random.randint(0, 9)}%"
        pitch = random.choice(["+0Hz", "+3Hz", "-3Hz", "+4Hz", "-4Hz"])
        raw = workdir / f"_{tag}_{j}_raw.mp3"
        wds = await synth_words(sent, raw, rate=rate, pitch=pitch)
        wav = workdir / f"_{tag}_{j}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
                        "-ar", str(_TTS_RATE), "-ac", "1", "-c:a", "pcm_s16le",
                        str(wav)], capture_output=True, check=True)
        raw.unlink()
        with wave.open(str(wav), "rb") as w:
            pcm = _trim_tail(w.readframes(w.getnframes()))
        wav.unlink()
        for w in wds:
            words.append({"s": w["s"] + tcur, "e": w["e"] + tcur, "t": w["t"]})
        chunks.append(pcm)
        tcur += len(pcm) / (_TTS_RATE * 2)
        if spoken < len(sentences):
            chunks.append(sil)
            tcur += _SENT_GAP
    return b"".join(chunks), words, tcur


_STRIP_PUNC = re.compile(r"[^0-9A-Za-z\u4e00-\u9fff\u3400-\u4dbf]")


def map_sentences(words: list[dict], sents: list[str], sec_dur: float) -> list[dict]:
    """把词级时间戳归到句子上 → 每句真实 start/end。"""
    out, wi, consumed = [], 0, 0
    for sent in sents:
        target = _STRIP_PUNC.sub("", sent)
        if not target:
            continue
        st = None
        while wi < len(words):
            w = words[wi]
            wi += 1
            frag = _STRIP_PUNC.sub("", w.get("t") or "")
            if st is None:
                st = w["s"]
            if not frag:
                continue
            consumed += len(frag)
            en = w["e"]
            if consumed >= len(target):
                out.append({"text": sent, "start": st, "end": en})
                consumed, st = 0, None
                break
        if st is not None:  # 词耗尽句子没闭合 → 用段尾兜底
            out.append({"text": sent, "start": st, "end": sec_dur})
            consumed = 0
    # 校验: 句子数对不上 → 整段均匀分配兜底
    if len(out) != len([s for s in sents if _STRIP_PUNC.sub("", s)]):
        n = max(len(sents), 1)
        span = sec_dur / n
        return [{"text": s, "start": i * span,
                 "end": (i + 1) * span - 0.05} for i, s in enumerate(sents)]
    return out


async def stage_tts(proj: Path):
    script = parse_script(proj)
    audio = proj / "audio"
    audio.mkdir(exist_ok=True)
    segs, t0 = [], 0.0
    parts = []
    for i, sec in enumerate(script["sections"]):
        spoken = "".join(sec["lines"])
        if not spoken:
            continue
        print(f"[TTS] 段{i} {sec['screen'][:14]}… ({len(spoken)}字)")
        sents = split_sentences(spoken)
        pcm, words, dur = await synth_section(sents, audio, f"sec{i}")
        pcmf = audio / f"_sec{i}.pcm"
        pcmf.write_bytes(pcm)
        for m in map_sentences(words, sents, dur):
            segs.append({"section": i, "screen": sec["screen"],
                         "text": m["text"],
                         "start": round(t0 + m["start"], 3),
                         "end": round(t0 + min(m["end"], dur) , 3)})
        sec["t0"] = round(t0, 3)
        sec["dur"] = round(dur, 3)
        t0 += dur
        parts.append(pcmf)

    # PCM 直拼 → voice.wav（字节级精确时长）→ 一次性编码 voice.mp3
    import wave
    voice = audio / "voice.mp3"
    voice_wav = audio / "voice.wav"
    with wave.open(str(voice_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(_TTS_RATE)
        for p in parts:
            w.writeframes(p.read_bytes())
    for p in parts:
        p.unlink()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(voice_wav),
                    "-c:a", "libmp3lame", "-b:a", "96k", str(voice)],
                   capture_output=True, check=True)
    voice_wav.unlink()

    # SRT（真实时间轴）
    def ts(x):
        return f"{int(x//3600):02}:{int(x%3600//60):02}:{x%60:06.3f}".replace(".", ",")
    srt = []
    for i, m in enumerate(segs, 1):
        srt.append(f"{i}\n{ts(m['start'])} --> {ts(min(m['end'], t0))}\n{m['text']}\n")
    (audio / "subs.srt").write_text("\n".join(srt), encoding="utf-8")
    (audio / "segments.json").write_text(
        json.dumps({"voice": VOICE, "rate": RATE, "duration": round(t0, 3),
                    "segments": segs}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"[OK] voice.mp3 {t0:.1f}s, {len(segs)} 句字幕（真实时间轴） → {audio}")


# ─────────────────────────── 卡片（封面海报 + 纯背景） ───────────────────────────

def _font(size, bold=True):
    from PIL import ImageFont
    for fp in ([r"C:\Windows\Fonts\msyhbd.ttc"] if bold else []) + \
              [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    from PIL import ImageFont
    return ImageFont.load_default()


def _wrap(text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if font.getbbox(cur + ch)[2] > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def make_cover(title: str, chip: str, out: Path):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):  # 深色垂直渐变
        k = y / H
        r = int(INK[0] + (24 - INK[0]) * k)
        g = int(INK[1] + (30 - INK[1]) * k)
        b = int(INK[2] + (44 - INK[2]) * k)
        for x in range(0, W, 4):
            for dx in range(4):
                if x + dx < W:
                    px[x + dx, y] = (r, g, b)
    d = ImageDraw.Draw(img)
    # 右上角巨大引号装饰
    fq = _font(360)
    d.text((W - 480, -140), "”", font=fq, fill=(28, 34, 50))
    # 顶部 chip
    if chip:
        f_chip = _font(40)
        tw = f_chip.getbbox(chip)[2]
        d.rounded_rectangle([120, 110, 120 + tw + 76, 196], 43, fill=ACCENT)
        d.text((158, 126), chip, font=f_chip, fill=(10, 10, 12))
    # 大标题（"诺奖级"高亮橙）；字号自动收缩保证单行不孤字
    size = min(128, max(72, int((W - 360) / max(len(title), 1))))
    f_big = _font(size)
    y = 380
    for raw in _wrap(title, f_big, W - 320)[:2]:
        x = 150
        for seg in re.split(r"(诺奖级)", raw):
            if not seg:
                continue
            color = ACCENT if seg == "诺奖级" else (245, 247, 250)
            d.text((x, y), seg, font=f_big, fill=color)
            x += f_big.getbbox(seg)[2]
        y += 170
    # 底部品牌条
    d.rectangle([150, H - 170, 310, H - 158], fill=ACCENT)
    f_brand = _font(44)
    d.text((150, H - 130), "丰羽 · F｜判断力值钱", font=f_brand, fill=(200, 205, 214))
    img.save(out, "JPEG", quality=92)


def make_bg(sec: dict, out: Path, idx: int):
    """段背景图: 只有显式 > 图: 关键词 才找照片; 默认走设计背景
    （墨底渐变 + 巨型水印字 + 右下角暗橙光晕）—— 宁可没有, 不要错配。"""
    from PIL import Image, ImageDraw, ImageFilter
    ok = False
    kw = sec.get("图", "")
    if kw:
        try:
            from photo_db import download_photo
            ok = download_photo(kw, out, idx)
        except Exception:
            pass
    if ok:
        img = Image.open(out).convert("RGB").resize((W, H), Image.LANCZOS)
    else:
        # 墨底垂直渐变
        img = Image.new("RGB", (W, H))
        px = img.load()
        for y in range(H):
            k = y / H
            r = int(INK[0] + (26 - INK[0]) * k)
            g = int(INK[1] + (33 - INK[1]) * k)
            b = int(INK[2] + (50 - INK[2]) * k)
            for x in range(0, W, 4):
                for dx in range(4):
                    if x + dx < W:
                        px[x + dx, y] = (r, g, b)
        d = ImageDraw.Draw(img)
        # 巨型水印字（比底色略亮, 压得住又不抢内容）
        wm = sec.get("水印") or (sec.get("卡") or sec["screen"])[:1]
        if wm:
            f = _font(780)
            d.text((W - 1020, H - 900), wm, font=f, fill=(21, 27, 40))
        # 右下角暗橙光晕
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).ellipse([W - 760, H - 420, W + 420, H + 380], fill=30)
        mask = mask.filter(ImageFilter.GaussianBlur(190))
        img = Image.composite(Image.new("RGB", (W, H), (46, 30, 12)), img, mask)
    # 左→右轻渐变（对比度交给渲染端 .shade）
    ov = Image.new("L", (W, H))
    opx = ov.load()
    for x in range(W):
        a = int(80 - 50 * (x / W))
        for y in range(0, H, 8):
            for dy in range(8):
                if y + dy < H:
                    opx[x, y + dy] = a
    img = Image.composite(Image.new("RGB", (W, H), (8, 10, 16)), img, ov)
    img.save(out, "JPEG", quality=88)


def stage_cards(proj: Path):
    script = parse_script(proj)
    cards = proj / "cards"
    cards.mkdir(exist_ok=True)
    cover = cards / "cover.jpg"
    make_cover(script["title"], script["cover_word"], cover)
    print(f"[OK] 封面海报 → {cover}")
    for i, sec in enumerate(script["sections"]):
        bg = cards / f"bg_{i:02d}.jpg"
        make_bg(sec, bg, i)
        tag = f"photo:{sec['图']}" if sec.get("图") else f"设计·水印[{sec.get('水印','')}]"
        print(f"[OK] bg_{i:02d}.jpg ← {sec['screen'][:14]} ({tag})")


# ─────────────────────────── 渲染（composition v5） ───────────────────────────

def build_html(script: dict, segs: list[dict], duration: float, pid: str) -> str:
    tl, secs_html = [], []

    def add(s):
        tl.append(s)

    intro_end = min([m["end"] for m in segs] or [2.6]) + 0.15  # 封面=第一句说完
    n_secs = len([s for s in script["sections"] if "t0" in s])
    for i, sec in enumerate(script["sections"]):
        if "t0" not in sec:
            continue
        s0, dur = sec["t0"], sec["dur"]
        e = s0 + dur
        ms = [m for m in segs if m["section"] == i]
        subs = []
        for j, m in enumerate(ms):
            body = accent_html(m["text"])
            has_pk = 'class="pk"' in body
            subs.append(
                f'<div id="s{i}_{j}" class="sub" style="opacity:0">{body}</div>')
            st, en = m["start"], max(m["end"] - 0.12, m["start"] + 0.6)
            add(f"tl.fromTo('#s{i}_{j}',{{opacity:0,y:22}},{{opacity:1,y:0,duration:.22,ease:'power2.out'}},{st:.2f});")
            add(f"tl.to('#s{i}_{j}',{{opacity:0,duration:.18}},{en:.2f});")
            if has_pk:
                add(f"tl.fromTo('#s{i}_{j} .pk',{{scale:1.35,color:'#ffffff'}},{{scale:1,color:'{ACCENT_HEX}',duration:.3,ease:'power3.out'}},{st+0.12:.2f});")
        accent = ACCENT_HEX
        secs_html.append(f'''
    <div id="c{i}" style="position:absolute;inset:0;opacity:0">
      <div class="bg" id="bg{i}" style="background-image:url('images/bg_{i:02d}.jpg')"></div>
      <div class="shade"></div>
      <div style="position:absolute;top:64px;left:90px;right:120px">
        <div style="display:flex;align-items:center;gap:18px">
          <div style="font:800 30px 'Microsoft YaHei';color:{accent};letter-spacing:2px">{i+1:02d}</div>
          <div style="height:2px;flex:0 0 64px;background:{accent}"></div>
          <div style="font:700 26px 'Microsoft YaHei';color:rgba(255,255,255,.55);letter-spacing:6px">{sec['name']}</div>
        </div>
        <div id="t{i}" style="margin-top:18px;font:900 78px/1.25 'Microsoft YaHei';color:#fff;text-shadow:0 4px 24px rgba(0,0,0,.85)">{sec['screen']}</div>
      </div>
      {''.join(subs)}
    </div>''')
        last = (i == n_secs - 1)
        add(f"tl.fromTo('#c{i}',{{opacity:0}},{{opacity:1,duration:.35,ease:'power1.out'}},{s0:.2f});")
        add(f"tl.fromTo('#bg{i}',{{scale:1.06}},{{scale:1.16,duration:{dur:.2f},ease:'none'}},{s0:.2f});")
        add(f"tl.fromTo('#t{i}',{{x:-64,opacity:0}},{{x:0,opacity:1,duration:.5,ease:'power3.out'}},{s0:.2f});")
        if not last:
            add(f"tl.to('#c{i}',{{opacity:0,duration:.3}},{e-0.28:.2f});")

    total = f"{duration:.2f}"
    html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=1920,height=1080">
<title>{script['title']}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1920px;height:1080px;overflow:hidden;background:#000;
  font-family:'Microsoft YaHei','Noto Sans SC',sans-serif}}
.bg{{position:absolute;inset:0;background-size:cover;background-position:center;
  filter:brightness(.92) saturate(1.08)}}
.shade{{position:absolute;inset:0;
  background:linear-gradient(90deg,rgba(6,8,14,.58) 0%,rgba(6,8,14,.16) 55%,rgba(6,8,14,.34) 100%),
             linear-gradient(180deg,rgba(6,8,14,.30) 0%,rgba(6,8,14,0) 30%,rgba(6,8,14,.55) 100%)}}
.sub{{position:absolute;left:0;right:0;bottom:132px;text-align:center;
  padding:0 200px;font:700 46px/1.5 'Microsoft YaHei';color:#fff;
  text-shadow:0 2px 6px rgba(0,0,0,.9),0 6px 26px rgba(0,0,0,.9)}}
.sub .pk{{color:{ACCENT_HEX};display:inline-block}}
#intro{{position:absolute;inset:0;background:rgba(7,9,15,.86);z-index:9;
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:34px}}
#intro .chip{{font:800 34px 'Microsoft YaHei';color:#0a0a0c;background:{ACCENT_HEX};
  padding:10px 34px;border-radius:40px;letter-spacing:4px}}
#intro .big{{font:900 100px/1.3 'Microsoft YaHei';color:#fff;text-align:center;
  text-shadow:0 6px 30px rgba(0,0,0,.9)}}
#outro{{position:absolute;inset:0;background:rgba(5,7,12,.66);z-index:9;opacity:0;
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px}}
#outro .b1{{font:900 84px 'Microsoft YaHei';color:#fff}}
#outro .b1 span{{color:{ACCENT_HEX}}}
#outro .b2{{font:600 36px 'Microsoft YaHei';color:rgba(255,255,255,.8);letter-spacing:3px}}
#bar{{position:absolute;left:0;bottom:0;height:6px;width:100%;background:{ACCENT_HEX};
  transform:scaleX(0);transform-origin:left;z-index:10}}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
</head><body>
<div id="root" data-composition-id="{pid}" data-width="1920" data-height="1080" data-duration="{total}"
     style="position:absolute;inset:0;width:1920px;height:1080px;background:#0B0E14">
  <div class="clip" data-start="0" data-duration="{total}" data-track-index="1"
       style="position:absolute;inset:0;background:#0B0E14"></div>
{chr(10).join(secs_html)}
  <div id="intro">
    <div class="chip">{script['cover_word'] or '丰羽出品'}</div>
    <div class="big">{script['title']}</div>
  </div>
  <div id="outro">
    <div class="b1">丰羽 · <span>F</span></div>
    <div class="b2">判断力值钱 ｜ 评论区挑一句，我拆给你</div>
  </div>
  <div id="bar"></div>
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tl)}
tl.to('#intro',{{opacity:0,duration:.45,ease:'power1.in'}},{intro_end-0.4:.2f});
tl.set('#intro',{{display:'none'}},{intro_end:.2f});
tl.fromTo('#outro',{{opacity:0}},{{opacity:1,duration:.5}},{duration-3.1:.2f});
tl.to('#bar',{{scaleX:1,duration:{duration:.2f},ease:'none'}},0);
window.__timelines['{pid}'] = tl;
</script></body></html>'''
    return html


def build_html_slides(script: dict, segs: list[dict], duration: float,
                      pid: str, n_slides: int, layers: dict | None = None) -> str:
    """composition v7 · 幻灯场景化: guizang deck 分层截图 (底图+入场元素透明层),
    composition 用 GSAP 重放每页真实入场动画; 底部墨色字幕带 + 整句字幕 + 峰值词。
    slide 布局: slide_00=封面(intro), slide_01..N=各段, slide_{N+1}=收束(outro)。
    layers = shoot_layers 的 manifest.json（无则退回整页截图 + y settle）。"""
    BAND = 130
    tl, secs_html = [], []
    n_secs = len([s for s in script["sections"] if "t0" in s])
    lay_map = {s["idx"]: s for s in (layers or {}).get("slides", [])}
    # 封面停留到第一句话说完再切（用户反馈：口播没讲完封面就切页=错拍）
    intro_end = min([m["end"] for m in segs] or [2.6]) + 0.15
    for i, sec in enumerate(script["sections"]):
        if "t0" not in sec:
            continue
        s0, dur = sec["t0"], sec["dur"]
        e = s0 + dur
        ms = [m for m in segs if m["section"] == i]
        subs = []
        for j, m in enumerate(ms):
            body = accent_html(m["text"])
            has_pk = 'class="pk"' in body
            subs.append(
                f'<div id="s{i}_{j}" class="sub" style="opacity:0">{body}</div>')
            st, en = m["start"], max(m["end"] - 0.12, m["start"] + 0.6)
            tl.append(f"tl.fromTo('#s{i}_{j}',{{opacity:0,y:18}},{{opacity:1,y:0,duration:.22,ease:'power2.out'}},{st:.2f});")
            tl.append(f"tl.to('#s{i}_{j}',{{opacity:0,duration:.18}},{en:.2f});")
            if has_pk:
                tl.append(f"tl.fromTo('#s{i}_{j} .pk',{{scale:1.35,color:'#ffffff'}},{{scale:1,color:'{ACCENT_HEX}',duration:.3,ease:'power3.out'}},{st+0.12:.2f});")
        sl = min(i + 1, n_slides - 2)
        lay = lay_map.get(sl)
        if lay:
            inner = [f'''<img src="images/slides/layers/{lay['base']}" alt=""
                   style="position:absolute;left:0;top:0;width:1920px;height:{1080-BAND}px;object-fit:cover">''']
            for k, ly in enumerate(lay["layers"]):
                inner.append(
                    f'<img id="ly{i}_{k}" src="images/slides/layers/{ly["file"]}" alt="" '
                    f'style="position:absolute;left:{ly["x"]}px;top:{ly["y"]}px;'
                    f'width:{ly["width"]}px;height:{ly["height"]}px;opacity:0">')
            secs_html.append(f'''
    <div id="c{i}" style="position:absolute;inset:0;opacity:0">
      {chr(10).join(inner)}
      {''.join(subs)}
    </div>''')
            tl.append(f"tl.fromTo('#c{i}',{{opacity:0}},{{opacity:1,duration:.35,ease:'power1.out'}},{s0:.2f});")
            for k in range(len(lay["layers"])):
                tl.append(f"tl.fromTo('#ly{i}_{k}',{{opacity:0,y:26}},{{opacity:1,y:0,duration:.55,ease:'power2.out'}},{s0+0.12+k*0.12:.2f});")
        else:
            secs_html.append(f'''
    <div id="c{i}" style="position:absolute;inset:0;opacity:0">
      <img id="sl{i}" src="images/slides/video/slide_{sl:02d}.png" alt=""
           style="position:absolute;left:0;top:0;width:1920px;height:{1080-BAND}px;object-fit:cover">
      {''.join(subs)}
    </div>''')
            tl.append(f"tl.fromTo('#c{i}',{{opacity:0}},{{opacity:1,duration:.4,ease:'power1.out'}},{s0:.2f});")
            tl.append(f"tl.fromTo('#sl{i}',{{y:36}},{{y:0,duration:.6,ease:'power2.out'}},{s0:.2f});")
        last = (i == n_secs - 1)
        if not last:
            tl.append(f"tl.to('#c{i}',{{opacity:0,duration:.3}},{e-0.28:.2f});")

    total = f"{duration:.2f}"
    html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=1920,height=1080">
<title>{script['title']}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1920px;height:1080px;overflow:hidden;background:#0B0E14;
  font-family:'Microsoft YaHei','Noto Sans SC',sans-serif}}
#band{{position:absolute;left:0;bottom:0;width:1920px;height:{BAND}px;background:#0B0E14}}
.sub{{position:absolute;left:100px;right:100px;bottom:0;height:{BAND}px;z-index:5;
  display:flex;align-items:center;justify-content:center;text-align:center;
  font:700 50px/1.3 'Microsoft YaHei';color:#fff}}
.sub .pk{{color:{ACCENT_HEX};display:inline-block}}
#intro,#outro{{position:absolute;left:0;top:0;width:1920px;height:{1080-BAND}px;
  overflow:hidden;z-index:9}}
#outro{{opacity:0}}
#intro img,#outro img{{width:100%;height:100%;object-fit:cover}}
#bar{{position:absolute;left:0;bottom:0;height:6px;width:100%;background:#FF8A00;
  transform:scaleX(0);transform-origin:left;z-index:10}}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
</head><body>
<div id="root" data-composition-id="{pid}" data-width="1920" data-height="1080" data-duration="{total}"
     style="position:absolute;inset:0;width:1920px;height:1080px;background:#0B0E14">
  <div class="clip" data-start="0" data-duration="{total}" data-track-index="1"
       style="position:absolute;inset:0;background:#0B0E14"></div>
{chr(10).join(secs_html)}
  <div id="intro"><img src="images/slides/video/slide_00.png" alt=""></div>
  <div id="outro"><img src="images/slides/video/slide_{n_slides-1:02d}.png" alt=""></div>
  <div id="band"></div>
  <div id="bar"></div>
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tl)}
tl.fromTo('#intro img',{{y:30}},{{y:0,duration:.7,ease:'power2.out'}},0);
tl.to('#intro',{{opacity:0,duration:.45,ease:'power1.in'}},{intro_end-0.45:.2f});
tl.set('#intro',{{display:'none'}},{intro_end:.2f});
tl.fromTo('#outro',{{opacity:0}},{{opacity:1,duration:.5}},{duration-3.1:.2f});
tl.fromTo('#outro img',{{y:30}},{{y:0,duration:.6,ease:'power2.out'}},{duration-3.1:.2f});
tl.to('#bar',{{scaleX:1,duration:{duration:.2f},ease:'none'}},0);
window.__timelines['{pid}'] = tl;
</script></body></html>'''
    return html


def stage_render(proj: Path):
    script = parse_script(proj)
    segfile = proj / "audio" / "segments.json"
    voice = proj / "audio" / "voice.mp3"
    if not segfile.exists() or not voice.exists():
        print("[ERR] 缺 audio/segments.json 或 voice.mp3，先跑 tts")
        return
    data = json.loads(segfile.read_text(encoding="utf-8"))
    segs, duration = data["segments"], data["duration"]

    # 从字幕时间轴重建每段的起止（tts 阶段的 t0/dur 不在这个进程里）
    starts = sorted({m["section"]: min(x["start"] for x in segs if x["section"] == m["section"])
                     for m in segs}.values())
    for i, sec in enumerate(script["sections"]):
        ss = [m for m in segs if m["section"] == i]
        if not ss:
            continue
        t0 = min(m["start"] for m in ss)
        nxt = starts[starts.index(t0) + 1] if t0 in starts and starts.index(t0) + 1 < len(starts) else duration
        last_end = max(m["end"] for m in ss)
        sec["t0"] = t0
        sec["dur"] = round(min(max(last_end + 0.4, t0 + 2.0), nxt) - t0, 3)

    pid = "P" + re.sub(r"[^0-9A-Za-z]", "", proj.name)[:16]
    slides_dir = proj / "cards" / "slides" / "video"
    n_slides = len(list(slides_dir.glob("slide_*.png")))
    layers = None
    manifest = proj / "cards" / "slides" / "layers" / "manifest.json"
    if manifest.exists():
        layers = json.loads(manifest.read_text(encoding="utf-8"))
    if n_slides >= len(script["sections"]) + 2:
        html = build_html_slides(script, segs, duration, pid, n_slides, layers)
        mode = f"幻灯场景化: {n_slides} 页" + ("（分层入场动画）" if layers else "（整页截图）")
        print(f"[OK] {mode}接入 composition")
    else:
        html = build_html(script, segs, duration, pid)
        print("[..] 无幻灯截图, 走 v5 卡片模式")
    (VIDS / "index.html").write_text(html, encoding="utf-8")

    if (VIDS / "images").exists():
        shutil.rmtree(VIDS / "images")
    shutil.copytree(proj / "cards", VIDS / "images")
    print(f"[OK] composition {pid} ({duration:.1f}s) → {VIDS/'index.html'}")

    r = subprocess.run("npx hyperframes@0.7.40 render", cwd=str(VIDS), shell=True,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=900)
    if r.returncode != 0:
        print(f"[ERR] 渲染失败: {(r.stderr or '')[-500:]}")
        return
    renders = sorted((VIDS / "renders").glob("*.mp4"),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    if not renders:
        print("[ERR] 无渲染输出")
        return

    final = proj / "final.mp4"
    bgms = sorted((proj / "bgm").glob("*.*")) if (proj / "bgm").exists() else []
    # SFX 层: 每段开头 whoosh 转场（音效库入库 pipeline/sfx, 全代码铁律）
    sfx = sorted(SFX_DIR.glob("whoosh*.mp3")) if SFX_DIR.exists() else []
    whoosh = sfx[0] if sfx else None
    section_starts = [sec["t0"] for sec in script["sections"] if "t0" in sec][1:]  # 首段无转场
    if bgms:
        bgm = bgms[0]
        st_fade = max(duration - 2.5, 0)
        # 声音三件套: BGM sidechain 人声闪避 + loudnorm -16 LUFS + SFX 转场层
        inputs = ["-i", str(renders[0]), "-i", str(voice),
                  "-stream_loop", "-1", "-i", str(bgm)]
        for t0 in section_starts:
            if whoosh:
                inputs += ["-i", str(whoosh)]
        parts = [f"[2:a]highpass=f=60,afftdn=nr=12:nf=-25,volume=-13dB,afade=t=in:d=2,afade=t=out:st={st_fade:.2f}:d=2.5[bg]",
                 f"[bg][1:a]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=350[bgd]"]
        for k in range(len(section_starts)):
            parts.append(f"[{3+k}:a]volume=-9dB,adelay={int(section_starts[k]*1000)}|{int(section_starts[k]*1000)}[sx{k}]")
        mix_in = "[1:a][bgd]" + "".join(f"[sx{k}]" for k in range(len(section_starts)))
        parts.append(f"{mix_in}amix=inputs={2+len(section_starts)}:duration=first:normalize=0[mix]")
        parts.append(f"[mix]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
        subprocess.run(["ffmpeg", "-y", *inputs,
                        "-filter_complex", ";".join(parts),
                        "-map", "0:v", "-map", "[a]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                        str(final)], capture_output=True, timeout=180)
        print(f"[OK] 声音三件套: BGM {bgm.name}（-13dB sidechain 闪避 + loudnorm -16 LUFS）"
              f" + whoosh 转场 {len(section_starts)} 处")
    else:
        subprocess.run(["ffmpeg", "-y", "-i", str(renders[0]), "-i", str(voice),
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                        str(final)], capture_output=True, timeout=120)
    print(f"[OK] 成片 → {final} ({final.stat().st_size/1048576:.1f} MB)")

    # QA 抽帧：片头/片中两句/片尾
    qa = proj / "qa"
    qa.mkdir(exist_ok=True)
    for old in qa.glob("f_*.jpg"):
        old.unlink()  # 清掉上一轮同点位旧帧, 防验收时新旧混淆
    pts = sorted({1.2, duration * 0.25, duration * 0.5, duration * 0.75,
                  max(duration - 4, 1)})
    for t in pts:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                        "-i", str(final), "-frames:v", "1",
                        str(qa / f"f_{t:05.1f}.jpg")], capture_output=True)
    print(f"[OK] QA 抽帧 {len(pts)} 张 → {qa}")


# ─────────────────────────── 海报 + 上传包（v9 策划 ⑤⑦：生成视频顺手产出） ───────────────────────────

def stage_poster(proj: Path):
    """三尺寸海报（16:9/9:16/1:1）→ projects/<项目>/poster/，文案自动取标题+封面词+卡句。"""
    import poster as poster_mod
    script = parse_script(proj)
    out = poster_mod.generate(proj, script)
    print(f"[OK] 海报三尺寸 → {out}")


def stage_package(proj: Path):
    """上传包 → projects/<项目>/upload/upload_data.json（项目本地，全在项目里）。
    中央队列登记（要不要上传的点头动作）= step4_queue.py --project <名>，此处不代签。"""
    script = parse_script(proj)
    spoken = "".join("".join(s["lines"]) for s in script["sections"])
    final = next((c for c in (proj / "final.mp4",) if c.exists()), None)
    if not final:
        print("[ERR] 缺 final.mp4，先跑 render")
        return
    up = proj / "upload"
    up.mkdir(exist_ok=True)
    covers = {}
    for name in ("cover_16x9", "cover_9x16", "cover_1x1"):
        for ext in (".jpg", ".png"):
            src = proj / "poster" / f"{name}{ext}"
            if src.exists():
                shutil.copy(src, up / f"{name}{ext}")
                covers[name] = str((up / f"{name}{ext}")).replace("\\", "/")
                break
    payload = {
        "file": str(final).replace("\\", "/"),
        "title": script["title"],
        "desc": spoken[:280],
        "tags": "商业,科技,艺术,时事评论,真实观点",
        "covers": covers,
        "note": "项目本地上传包；发布登记走 pipeline/step4_queue.py --project",
    }
    (up / "upload_data.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[OK] 上传包 → {up}（标题/简介/标签/三尺寸封面）")
    print(f"[?] 要不要上传？点头动作: python pipeline/step4_queue.py --project {proj.name}")


# ─────────────────────────── 人设评审（规则运行时读自 docs/01-人设/） ───────────────────────────

def stage_review(proj: Path):
    """按人设 MD 评审文案: 红线/报告体/钩子/类比≤claim/出处/节奏。报告落 qa/review.md。
    换人设 = 换 docs/01-人设/ 下的 MD, 评价标准随之改变。"""
    from persona import check_boundary
    text = (proj / "文案.md").read_text(encoding="utf-8")
    script = parse_script(proj)
    persona_dir = BASE / "docs" / "01-人设"
    rows = []

    def add(name, result, note):
        rows.append((name, result, note))

    hits = check_boundary(text, script["title"])
    add("六条红线", "PASS" if not hits else "FAIL",
        "、".join(hits) if hits else "无命中（规则源: 04-人设边界.md）")

    banned = []
    f3 = persona_dir / "03-语言风格.md"
    if f3.exists():
        for ln in f3.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s.startswith("|") and "✅" not in s and "不用" not in s:
                qs = re.findall(r'"([^"]+)"', s)
                if len(qs) >= 2:
                    banned.append(qs[-1])
    hits2 = [b for b in banned if b in text]
    add("报告体黑名单", "PASS" if not hits2 else "FAIL",
        f"规则源: 03-语言风格.md（{len(banned)} 条） 命中: {'、'.join(hits2) or '无'}")

    secs = script["sections"]
    first = "".join(secs[0]["lines"]) if secs else ""
    last = "".join(secs[-1]["lines"]) if secs else ""
    ok_open = ("你" in first[:40]) or ("？" in first[:60]) or ("我" in first[:20])
    add("开场钩子", "PASS" if ok_open else "WARN",
        "规则源: 03-语言风格.md 钩子库" + ("" if ok_open else "（开场缺第二人称/疑问/自指）"))
    ok_close = any(k in last for k in ("评论区", "你觉得", "关注", "吵", "拆"))
    add("结尾互动钩子", "PASS" if ok_close else "WARN",
        "规则源: 03-语言风格.md 结尾库" + ("" if ok_close else "（结尾缺互动号召）"))

    marks = ("就像", "好比", "相当于", "如同", "比如说")
    warn = []
    for sec in secs:
        sents = split_sentences("".join(sec["lines"]))
        for k, s in enumerate(sents):
            if any(m in s for m in marks) and k > 0 and len(s) > len(sents[k - 1]):
                warn.append(f"[{sec['screen'][:10]}] 类比{len(s)}字 > 前句{len(sents[k-1])}字")
    add("类比≤claim", "WARN" if warn else "PASS",
        "；".join(warn) or "规则源: 01-核心定位.md（启发式检查）")

    add("claim 出处", "PASS" if script["source"] else "WARN",
        script["source"] or "缺 > 来源: 行（论证层 claim 必须有出处）")

    all_s = [s for sec in secs for s in split_sentences("".join(sec["lines"]))]
    avg = sum(len(s) for s in all_s) / max(len(all_s), 1)
    add("节奏·平均句长", "PASS" if avg <= 32 else "WARN",
        f"{avg:.0f} 字/句（暴躁短句目标 ≤32, 规则源: 02-暴躁模式.md）")

    qa = proj / "qa"
    qa.mkdir(exist_ok=True)
    lines = [f"# 人设评审报告 — {proj.name}", "",
             "- 评审规则运行时读自 docs/01-人设/*.md + lib/persona.py 红线", "",
             "| 检查项 | 结果 | 说明 |", "|---|---|---|"]
    for n, r, note in rows:
        lines.append(f"| {n} | {r} | {note} |")
    (qa / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for n, r, note in rows:
        print(f"[{r}] {n}: {note}")
    print(f"[OK] 评审报告 → {qa / 'review.md'}")


# ─────────────────────────── 入口 ───────────────────────────

def main():
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    stage = sys.argv[2] if len(sys.argv) > 2 else "all"
    proj = Path(name) if Path(name).is_absolute() else PROJECTS / name
    if not (proj / "文案.md").exists():
        print(f"[ERR] {proj}/文案.md 不存在")
        sys.exit(1)
    if stage in ("tts", "all"):
        asyncio.run(stage_tts(proj))
    if stage in ("cards", "all"):
        stage_cards(proj)
    if stage in ("slides", "all"):
        ppt = proj / "ppt" / "index.html"
        if ppt.exists():
            import shoot_slides
            shoot_slides.shoot(proj / "ppt", proj / "cards" / "slides", 1920, 1080)
            shoot_slides.shoot(proj / "ppt", proj / "cards" / "slides" / "video", 1920, 950)
            shoot_slides.shoot_layers(proj / "ppt", proj / "cards" / "slides" / "layers", 1920, 950)
        else:
            print("[..] 无 ppt/index.html, 跳过幻灯截图（render 将走 v5 卡片模式）")
    if stage in ("render", "all"):
        stage_render(proj)
    if stage in ("poster", "all"):
        stage_poster(proj)
    if stage in ("package", "all"):
        stage_package(proj)
    if stage in ("review", "all"):
        stage_review(proj)


if __name__ == "__main__":
    main()
