#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia B线 — 阶段B1：语音转文字 (faster-whisper)

输入: 视频/音频文件路径 (用户提供的原始素材)
输出:
  pipeline/output/<vid_id>/transcript.json   — 词级时间戳
  pipeline/output/<vid_id>/transcript.srt    — SRT 字幕文件

依赖: pip install faster-whisper

用法:
  python stepB1_transcribe.py "C:/path/to/video.mp4"
  python stepB1_transcribe.py "C:/path/to/audio.wav" --model large-v3
"""
import json
import re
import sys
import time
from pathlib import Path

# ── 编码修复 (Windows GBK) ──
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"

# ── 默认参数 ──
DEFAULT_MODEL = "large-v3"
DEFAULT_LANGUAGE = "zh"
DEFAULT_DEVICE = "auto"       # auto / cpu / cuda
DEFAULT_COMPUTE = "auto"      # auto / int8 / float16 / float32


def vid_id_from_path(filepath: Path) -> str:
    """从文件名生成 vid_id，去掉扩展名，特殊字符替换为下划线。"""
    stem = filepath.stem
    stem = re.sub(r'[^\w\-.]', '_', stem)
    return stem[:60]  # 截断过长文件名


def format_srt_time(seconds: float) -> str:
    """秒数 → SRT 时间格式 HH:MM:SS,mmm"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_word_entries(result):
    """
    从 faster-whisper 结果提取词级时间戳。
    返回 list[dict]，每个 dict 包含 word / start / end。
    """
    words = []
    for seg in result.segments:
        if not seg.words:
            # 没有词级数据时，按字符等分该段
            text = seg.text.strip()
            if not text:
                continue
            n = len(text)
            dur = seg.end - seg.start
            char_dur = dur / n if n else 0
            for i, ch in enumerate(text):
                words.append({
                    "word": ch,
                    "start": round(seg.start + i * char_dur, 3),
                    "end": round(seg.start + (i + 1) * char_dur, 3),
                })
        else:
            for w in seg.words:
                words.append({
                    "word": w.word.strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                })
    return words


def words_to_srt_segments(words, max_chars=25):
    """
    将词级列表合并为 SRT 字幕段落。
    每段最多 max_chars 个字符，遇到标点或停顿自动断句。
    """
    segments = []
    buf_words = []
    buf_text = ""
    buf_start = None

    for w in words:
        if buf_start is None:
            buf_start = w["start"]

        candidate = buf_text + w["word"]
        # 在标点处或达到字符上限时断句
        is_punct = w["word"] and w["word"][-1] in "，。！？、；：,.!?;:"
        if len(candidate) > max_chars or is_punct:
            if buf_text.strip():
                segments.append({
                    "start": buf_start,
                    "end": buf_words[-1]["end"],
                    "text": buf_text.strip(),
                })
            buf_words = [w]
            buf_text = w["word"]
            buf_start = w["start"]
        else:
            buf_words.append(w)
            buf_text = candidate

    # 尾段
    if buf_text.strip() and buf_words:
        segments.append({
            "start": buf_start,
            "end": buf_words[-1]["end"],
            "text": buf_text.strip(),
        })

    return segments


def write_srt(srt_path: Path, segments):
    """写入 SRT 字幕文件。"""
    lines = []
    for i, seg in enumerate(segments, 1):
        lines.append(str(i))
        lines.append(
            f"{format_srt_time(seg['start'])} --> {format_srt_time(seg['end'])}"
        )
        lines.append(seg["text"])
        lines.append("")
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def run(input_path: Path, model_name: str, language: str, device: str, compute: str):
    """主流程：加载模型 → 转写 → 输出 JSON + SRT。"""
    if not input_path.exists():
        print(f"[ERR] 文件不存在: {input_path}")
        sys.exit(1)

    vid_id = vid_id_from_path(input_path)
    out_dir = OUT / vid_id
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "transcript.json"
    srt_path = out_dir / "transcript.srt"

    print(f"[..] 输入: {input_path}")
    print(f"[..] 输出目录: {out_dir}")
    print(f"[..] 模型: {model_name} | 语言: {language} | 设备: {device}")

    # ── 1. 加载 faster-whisper ──
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("[ERR] 未安装 faster-whisper，请运行: pip install faster-whisper")
        sys.exit(1)

    print("[..] 加载模型中 (首次可能需要下载，约 3GB)...")
    t0 = time.time()

    # 设备与计算精度自动选择
    if device == "auto":
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"

    if compute == "auto":
        compute = "int8" if device == "cpu" else "float16"

    model = WhisperModel(
        model_name,
        device=device,
        compute_type=compute,
    )
    print(f"[OK] 模型加载完成 ({time.time() - t0:.1f}s) 设备={device} 精度={compute}")

    # ── 2. 转写 ──
    print("[..] 转写中，请耐心等待...")
    t1 = time.time()

    segments_gen, info = model.transcribe(
        str(input_path),
        language=language,
        word_timestamps=True,
        vad_filter=True,             # VAD 去静音，加速
        vad_parameters=dict(
            min_silence_duration_ms=500,
        ),
    )

    print(f"[..] 检测语言: {info.language} (置信度 {info.language_probability:.2f})")
    print(f"[..] 总时长: {info.duration:.1f}s")

    # 收集所有 segment（生成器需要完整遍历）
    segments = list(segments_gen)
    print(f"[OK] 转写完成 ({time.time() - t1:.1f}s) 共 {len(segments)} 段")

    # ── 3. 提取词级时间戳 ──
    result = type("Result", (), {"segments": segments})()
    words = build_word_entries(result)
    print(f"[OK] 提取到 {len(words)} 个词级时间戳")

    # ── 4. 构建完整文本 ──
    full_text = "".join(w["word"] for w in words)

    # ── 5. 生成 SRT 字幕段落 ──
    srt_segments = words_to_srt_segments(words, max_chars=30)
    print(f"[OK] 生成 {len(srt_segments)} 条字幕段落")

    # ── 6. 写入文件 ──
    # transcript.json
    transcript = {
        "vid_id": vid_id,
        "source_file": str(input_path),
        "language": info.language,
        "duration": round(info.duration, 2),
        "word_count": len(words),
        "segment_count": len(srt_segments),
        "full_text": full_text,
        "words": words,
        "srt_segments": srt_segments,
    }
    json_path.write_text(
        json.dumps(transcript, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] JSON → {json_path}")

    # transcript.srt
    write_srt(srt_path, srt_segments)
    print(f"[OK] SRT → {srt_path}")

    # ── 7. 预览 ──
    preview = full_text[:200] + ("..." if len(full_text) > 200 else "")
    print(f"\n--- 文本预览 ---\n{preview}\n----------------")

    return json_path, srt_path


# ── CLI ──
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python stepB1_transcribe.py <视频或音频文件> [--model large-v3] [--lang zh]")
        print("示例: python stepB1_transcribe.py C:/素材/interview.mp4")
        sys.exit(1)

    input_file = Path(sys.argv[1])
    model = DEFAULT_MODEL
    lang = DEFAULT_LANGUAGE
    device = DEFAULT_DEVICE
    compute = DEFAULT_COMPUTE

    # 解析可选参数
    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--model" and i + 1 < len(args):
            model = args[i + 1]; i += 2
        elif args[i] == "--lang" and i + 1 < len(args):
            lang = args[i + 1]; i += 2
        elif args[i] == "--device" and i + 1 < len(args):
            device = args[i + 1]; i += 2
        elif args[i] == "--compute" and i + 1 < len(args):
            compute = args[i + 1]; i += 2
        else:
            print(f"[ERR] 未知参数: {args[i]}")
            sys.exit(1)

    run(input_file, model, lang, device, compute)
