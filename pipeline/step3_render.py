#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线全自动流水线 — 阶段3：语音+图片→成片 (v2 图片版)

⚠️ 已退役（2026-09）：ffmpeg 静态图轮播 = PPT 风格，被砍。
默认链改走 step3b_hypeframe（分层）或 step3c_mpt（MPT 真实素材）。
本文件仅保留做兜底，直接运行会拒绝并指路。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.subs import split_smart, to_srt

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"


def check_ffmpeg() -> str:
    try:
        r = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=10)
        if r.returncode == 0:
            return "ffmpeg"
    except FileNotFoundError:
        pass
    for p in [r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"]:
        if Path(p).exists():
            return p
    return ""


def srt_escape(t: str) -> str:
    return t.replace("-->", "").replace("\n", " ")


def build_srt(chunks: list[str], total_chars: int, duration_s: float) -> str:
    """保留旧签名，内部走公共库（清洗+切短+单条封顶4s）。"""
    fixed: list[str] = []
    for c in chunks:
        fixed.extend(split_smart(c))
    return to_srt(fixed, max(1, sum(len(x) for x in fixed)), duration_s)


def get_images(d: Path) -> list[Path]:
    """获取 images/ 目录下的图片列表。"""
    img_dir = d / "images"
    if not img_dir.exists():
        return []
    imgs = sorted(img_dir.glob("section_*.jpg"))
    return imgs


def build_image_slideshow(images: list[Path], duration: float, w=1920, h=1080) -> tuple[list[str], str]:
    """构建 ffmpeg concat 滤镜，循环图片覆盖整个视频时长。
    返回: (extra_inputs, filter_str) — filter_str 输出无标签，可直接逗号链。
    """
    if not images:
        return [], ""

    n = len(images)
    per_img = duration / n

    inputs = []
    filters = []
    for i, img in enumerate(images):
        inputs.extend(["-loop", "1", "-t", f"{per_img:.2f}", "-i", str(img)])
        filters.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}]")

    # 拼接所有图片流 — 不加标签, 让逗号链消费
    concat_inputs = "".join(f"[v{i}]" for i in range(n))
    filters.append(f"{concat_inputs}concat=n={n}:v=1:a=0")

    return inputs, ";".join(filters)


def main(tid: str):
    d = OUT / tid
    voice = d / "voice.mp3"
    meta_f = d / "tts_meta.json"
    if not voice.exists():
        print("[ERR] 先跑 step2_tts.py 生成语音")
        sys.exit(1)

    ff = check_ffmpeg()
    if not ff:
        print("[ERR] 未找到 ffmpeg。请安装: winget install Gyan.FFmpeg")
        sys.exit(2)

    # 1) 探测音频时长
    probe = subprocess.run(
        [ff, "-i", str(voice), "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", probe.stderr)
    if not m:
        print("[ERR] 无法探测音频时长")
        sys.exit(1)
    duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    print(f"[INFO] 音频时长 {duration:.1f}s")

    # 2) 从 script.md 重建分段做字幕
    script = (d / "script.md").read_text(encoding="utf-8")
    body = [ln.strip() for ln in script.splitlines()
            if ln.strip() and not ln.strip().startswith(("#", ">", "-", "|", "`"))]
    full = "".join(body)
    chunks = re.split(r"(?<=[。！？!?])", full)
    chunks = [c for c in chunks if c][:50]

    # 3) 写 SRT
    srt = build_srt(chunks, len(full), duration)
    srt_file = d / "subs.srt"
    srt_file.write_text(srt, encoding="utf-8")

    # 4) 获取配图
    images = get_images(d)
    if images:
        print(f"[INFO] 使用 {len(images)} 张配图")
    else:
        print("[INFO] 无配图, 使用纯色背景")

    # 5) 提取标题
    title = ""
    for ln in script.splitlines():
        if ln.startswith("# "):
            title = ln[2:].strip()
            break
    fontfile = r"C\:/Windows/Fonts/msyhbd.ttc"
    title_safe = title.replace(":", "\\:").replace("'", "")
    final = d / "final.mp4"

    # 6) 构建 ffmpeg 命令
    cmd = [ff, "-y"]

    if images:
        # 图片幻灯片模式
        img_inputs, img_filter = build_image_slideshow(images, duration)
        cmd.extend(img_inputs)
        cmd.extend(["-i", str(voice)])

        # 逗号链: concat(无标签) → drawtext → subtitles → 输出
        filter_complex = (
            f"{img_filter},"
            f"drawtext=fontfile='{fontfile}':text='{title_safe}':"
            f"fontcolor=#FFD700:fontsize=64:x=(w-text_w)/2:y=80:"
            f"borderw=4:bordercolor=black,"
            f"subtitles='{srt_file.name}':force_style="
            f"'FontName=Microsoft YaHei,FontSize=18,PrimaryColour=&H00FFFFFF,"
            f"OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,"
            f"MarginV=60,BackColour=&H80000000'"
        )
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", f"{len(images)}:a",
        ])
    else:
        # 纯色背景模式 (v1 兼容)
        cmd.extend([
            "-f", "lavfi", "-i", f"color=c=0x0d0d12:s=1920x1080:d={duration:.2f}:r=30",
            "-i", str(voice),
        ])
        vf = (
            f"drawtext=fontfile='{fontfile}':text='{title_safe}':"
            f"fontcolor=#FFD700:fontsize=72:x=(w-text_w)/2:y=180:"
            f"borderw=4:bordercolor=black,"
            f"subtitles='{srt_file.name}':force_style="
            f"'FontName=Microsoft YaHei,FontSize=16,PrimaryColour=&H00FFFFFF,"
            f"OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,MarginV=90'"
        )
        cmd.extend(["-vf", vf])

    cmd.extend([
        "-shortest",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        str(final),
    ])

    # subtitles 滤镜需要在图片目录下运行
    r = subprocess.run(
        cmd, capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=str(d),
    )
    if r.returncode != 0:
        print("[FAIL] ffmpeg 合成失败:")
        print(r.stderr[-3000:])
        sys.exit(1)

    size_mb = final.stat().st_size / 1024 / 1024
    print(f"[OK] 成片已生成: {final} ({size_mb:.1f} MB)")

    # 7) 更新 meta
    meta = {
        "id": tid,
        "title": title,
        "duration_s": round(duration, 1),
        "video": str(final),
        "resolution": "1920x1080",
        "style": "v2-images",
        "images_count": len(images),
        "stage": "rendered",
    }
    old_meta = {}
    mf = d / "meta.json"
    if mf.exists():
        old_meta = json.loads(mf.read_text(encoding="utf-8"))
    old_meta.update(meta)
    mf.write_text(json.dumps(old_meta, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if "--force-ppt" not in sys.argv:
        print("[RETIRED] PPT 路线已砍。改走：step3b_hypeframe.py（分层）或 step3c_mpt.py（MPT 真实素材）。")
        print("真要兜底才加 --force-ppt。")
        sys.exit(4)
    main(sys.argv[1])
