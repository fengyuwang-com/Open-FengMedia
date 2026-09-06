#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia B线 — 阶段B2：高光片段自动剪辑

输入: stepB1 输出的 transcript.json
输出: pipeline/output/<vid_id>/clips/ 目录
  - clip_001.mp4, clip_002.mp4 ...  带字幕的短视频片段
  - clips_manifest.json              片段清单（时长、文本、分数）

策略:
  1. 基于转录文本的关键词命中 + 句子长度 + 情感词打分
  2. 在高分区间滑窗提取 15-60s 片段
  3. 去重合并相邻重叠片段
  4. 用 ffmpeg 硬编码字幕叠加导出

依赖: pip install moviepy
       ffmpeg 需在 PATH 中

用法:
  python stepB2_clip.py pipeline/output/<vid_id>/transcript.json
  python stepB2_clip.py pipeline/output/<vid_id>/transcript.json --source video.mp4
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

# ── 编码修复 (Windows GBK) ──
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent

# ── 剪辑参数 ──
CLIP_MIN_SEC = 15
CLIP_MAX_SEC = 60
CLIP_PADDING = 1.0        # 片段首尾各留 1 秒余量
OVERLAP_THRESHOLD = 0.5   # 两个片段重叠超 50% 则合并
FONT_SIZE = 22
FONT_COLOR = "white"
FONT_BORDER = 2
SUBTITLE_MARGIN = 10      # 字幕距底部像素

# ── 高光打分：关键词 + 情感权重 ──
HIGHLIGHT_KEYWORDS = {
    # 强关键词（直接相关）
    "核心": 3, "关键": 3, "真相": 3, "秘密": 3, "内幕": 3,
    "没想到": 3, "居然": 2, "竟然": 2, "震惊": 3, "震惊了": 3,
    "必须": 2, "一定要": 2, "千万": 2, "绝对": 2,
    "赚钱": 2, "亏钱": 2, "亏损": 2, "暴涨": 3, "暴跌": 3,
    "血亏": 3, "暴富": 3, "割韭菜": 3, "韭菜": 2,
    "说实话": 2, "老实说": 2, "坦白说": 2, "讲真": 2,
    # 情感词
    "妈的": 2, "卧槽": 2, "牛逼": 2, "扯淡": 2,
    "离谱": 2, "荒唐": 2, "疯狂": 2,
    # 观点词
    "我认为": 1, "我覺得": 1, "我觉得": 1, "我的看法": 1,
    "本质": 2, "底层": 2, "逻辑": 1, "根本": 1,
    # 数字（数据冲击）
    "万亿": 3, "百亿": 2, "十倍": 2, "翻倍": 2,
}

# 中文情感标点（句子情感强度标记）
EMOTION_PUNCTS = set("！!?？")


def load_transcript(json_path: Path) -> dict:
    """加载 stepB1 输出的 transcript.json。"""
    return json.loads(json_path.read_text(encoding="utf-8"))


def find_source_video(transcript: dict, explicit_source: Path | None, vid_dir: Path) -> Path | None:
    """定位原始视频文件。优先用 --source 参数，其次在 vid_id 目录下搜。"""
    if explicit_source and explicit_source.exists():
        return explicit_source

    # 在同目录下找视频/音频文件
    media_exts = {".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm", ".wav", ".mp3", ".m4a"}
    for f in vid_dir.iterdir():
        if f.suffix.lower() in media_exts and f.name != "clips":
            return f

    # 回溯到 transcript.json 里记录的源文件
    src = Path(transcript.get("source_file", ""))
    if src.exists():
        return src

    return None


def score_words(words: list[dict]) -> list[dict]:
    """
    给每个词打分。返回同样长度的 list，每个元素是 float 分数。
    """
    scores = []
    for w in words:
        text = w["word"]
        s = 0.0

        # 关键词匹配
        for kw, weight in HIGHLIGHT_KEYWORDS.items():
            if kw in text:
                s += weight

        # 情感标点
        if text and text[-1] in EMOTION_PUNCTS:
            s += 2.0

        scores.append(s)
    return scores


def sliding_window_score(words: list[dict], scores: list[float],
                         win_min: float, win_max: float) -> list[dict]:
    """
    在时间轴上滑窗，找高分区间。
    返回 list[dict]：{start, end, score, text}
    """
    if not words:
        return []

    total_duration = words[-1]["end"]
    candidates = []

    # 以不同窗口大小扫描
    for win_sec in [20, 30, 40, 50]:
        step = 5  # 滑动步长
        t = 0.0
        while t + win_sec <= total_duration + step:
            t_end = t + win_sec
            # 收集窗口内的词
            window_scores = []
            window_words = []
            for i, w in enumerate(words):
                if w["end"] > t and w["start"] < t_end:
                    window_scores.append(scores[i])
                    window_words.append(w)

            if not window_words:
                t += step
                continue

            # 时段得分 = 关键词分 × 时间密度
            seg_duration = window_words[-1]["end"] - window_words[0]["start"]
            if seg_duration < 1:
                t += step
                continue

            total_score = sum(window_scores) / (seg_duration / 10)  # 归一化
            text = "".join(w["word"] for w in window_words)

            candidates.append({
                "start": max(0, window_words[0]["start"] - CLIP_PADDING),
                "end": window_words[-1]["end"] + CLIP_PADDING,
                "score": round(total_score, 2),
                "text": text.strip(),
                "word_count": len(window_words),
            })
            t += step

    # 按分数排序
    candidates.sort(key=lambda c: c["score"], reverse=True)
    return candidates


def merge_overlapping(clips: list[dict], max_clips: int = 10) -> list[dict]:
    """合并重叠片段，返回去重后的 top N 片段。"""
    if not clips:
        return []

    # 先按开始时间排序以便合并
    clips.sort(key=lambda c: c["start"])
    merged = [clips[0]]

    for c in clips[1:]:
        last = merged[-1]
        overlap = min(last["end"], c["end"]) - max(last["start"], c["start"])
        duration = min(last["end"] - last["start"], c["end"] - c["start"])

        if duration > 0 and overlap / duration > OVERLAP_THRESHOLD:
            # 合并
            last["end"] = max(last["end"], c["end"])
            last["start"] = min(last["start"], c["start"])
            last["score"] = max(last["score"], c["score"])
            last["text"] = last["text"] + " ..." + c["text"]
        else:
            merged.append(c)

    # 按分数排序取 top N
    merged.sort(key=lambda c: c["score"], reverse=True)
    result = merged[:max_clips]

    # 最终按时间排序
    result.sort(key=lambda c: c["start"])

    # 截断过长片段
    for c in result:
        dur = c["end"] - c["start"]
        if dur > CLIP_MAX_SEC:
            # 保留前 CLIP_MAX_SEC 秒（高分通常在前半段）
            c["end"] = c["start"] + CLIP_MAX_SEC

    # 过滤过短片段
    result = [c for c in result if c["end"] - c["start"] >= CLIP_MIN_SEC]
    return result


def format_ffmpeg_time(seconds: float) -> str:
    """秒数 → HH:MM:SS.mmm"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def generate_srt片段(segments: list[dict], time_offset: float) -> str:
    """为单个片段生成 SRT 内容（时间已偏移至片段起点）。"""
    lines = []
    for i, seg in enumerate(segments, 1):
        start = seg["start"] - time_offset
        end = seg["end"] - time_offset
        if start < 0:
            start = 0
        lines.append(str(i))
        lines.append(f"{format_srt_time(start)} --> {format_srt_time(end)}")
        lines.append(seg["text"])
        lines.append("")
    return "\n".join(lines)


def format_srt_time(seconds: float) -> str:
    """秒数 → SRT 时间格式 HH:MM:SS,mmm"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def cut_with_ffmpeg(source: Path, clip: dict, srt_content: str, output: Path) -> bool:
    """
    用 ffmpeg 裁剪并叠加硬字幕。
    使用 subtitles filter 将 SRT 烧录到视频中。
    """
    start = format_ffmpeg_time(clip["start"])
    duration = clip["end"] - clip["start"]

    # 写入临时 SRT
    srt_tmp = output.parent / f"{output.stem}_sub.srt"
    srt_tmp.write_text(srt_content, encoding="utf-8")

    # ffmpeg 命令：
    # -ss 起始时间 -t 持续时长 → 裁剪
    # subtitles filter → 叠加字幕
    srt_escaped = str(srt_tmp).replace("\\", "/").replace(":", "\\:")
    vf = f"subtitles='{srt_escaped}':force_style='FontSize={FONT_SIZE},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline={FONT_BORDER},MarginV={SUBTITLE_MARGIN}'"

    cmd = [
        "ffmpeg", "-y",
        "-ss", start,
        "-t", f"{duration:.3f}",
        "-i", str(source),
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(output),
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            print(f"  [ERR] ffmpeg 失败: {result.stderr[-300:]}")
            return False
        return True
    except FileNotFoundError:
        print("[ERR] 未找到 ffmpeg，请安装后加入 PATH")
        return False
    except subprocess.TimeoutExpired:
        print(f"  [ERR] ffmpeg 超时 (>120s)")
        return False


def run(transcript_path: Path, source_video: Path | None = None, max_clips: int = 10):
    """主流程：分析转录 → 找高光 → 剪辑导出。"""
    if not transcript_path.exists():
        print(f"[ERR] transcript.json 不存在: {transcript_path}")
        sys.exit(1)

    transcript = load_transcript(transcript_path)
    vid_id = transcript.get("vid_id", transcript_path.parent.name)
    vid_dir = transcript_path.parent
    clips_dir = vid_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    words = transcript.get("words", [])
    srt_segments = transcript.get("srt_segments", [])

    if not words:
        print("[ERR] transcript.json 中没有 words 数据，请先运行 stepB1_transcribe.py")
        sys.exit(1)

    print(f"[..] vid_id: {vid_id}")
    print(f"[..] 词数: {len(words)} | 字幕段: {len(srt_segments)}")
    print(f"[..] 输出目录: {clips_dir}")

    # ── 1. 找原始视频 ──
    source = find_source_video(transcript, source_video, vid_dir)
    if not source:
        print("[ERR] 找不到原始视频文件。请用 --source 参数指定，或把视频放在同目录下。")
        print(f"  提示: 在 {vid_dir} 下放置与 vid_id 同名的 .mp4 文件")
        sys.exit(1)
    print(f"[OK] 源视频: {source}")

    # ── 2. 打分 ──
    scores = score_words(words)
    total_score = sum(scores)
    hit_words = [(w["word"], s) for w, s in zip(words, scores) if s > 0]
    print(f"[OK] 打分完成 | 总分 {total_score:.1f} | 命中词 {len(hit_words)}")
    if hit_words[:10]:
        preview = ", ".join(f"{w}({s:.0f})" for w, s in hit_words[:10])
        print(f"  高分词预览: {preview}")

    # ── 3. 滑窗找高光区间 ──
    candidates = sliding_window_score(words, scores, CLIP_MIN_SEC, CLIP_MAX_SEC)
    print(f"[OK] 候选高光窗口: {len(candidates)} 个")

    if not candidates:
        print("[WARN] 未找到高光片段，尝试降低阈值...")
        # 降级：取最长连续文本段
        candidates = [{
            "start": words[0]["start"],
            "end": min(words[-1]["end"], words[0]["start"] + CLIP_MAX_SEC),
            "score": 1.0,
            "text": "".join(w["word"] for w in words[:100]),
            "word_count": min(100, len(words)),
        }]

    # ── 4. 合并去重 ──
    clips = merge_overlapping(candidates, max_clips=max_clips)
    print(f"[OK] 最终 {len(clips)} 个片段:")
    for i, c in enumerate(clips, 1):
        dur = c["end"] - c["start"]
        print(f"  {i}. {format_ffmpeg_time(c['start'])} - {format_ffmpeg_time(c['end'])}"
              f" ({dur:.1f}s) 分数={c['score']:.1f}")

    # ── 5. 剪辑导出 ──
    manifest = []

    for i, clip in enumerate(clips, 1):
        clip_name = f"clip_{i:03d}.mp4"
        clip_output = clips_dir / clip_name

        print(f"[..] 导出片段 {i}/{len(clips)}: {clip_name} ...")

        # 生成该片段的字幕
        clip_srt_segments = [s for s in srt_segments
                             if s["end"] > clip["start"] and s["start"] < clip["end"]]
        srt_content = generate_srt片段(clip_srt_segments, clip["start"])

        ok = cut_with_ffmpeg(source, clip, srt_content, clip_output)
        if ok:
            size_kb = clip_output.stat().st_size / 1024
            print(f"  [OK] {clip_output.name} ({size_kb:.0f} KB)")
        else:
            print(f"  [ERR] 导出失败: {clip_name}")

        manifest.append({
            "index": i,
            "filename": clip_name,
            "start": round(clip["start"], 3),
            "end": round(clip["end"], 3),
            "duration": round(clip["end"] - clip["start"], 3),
            "score": clip["score"],
            "text": clip["text"][:200],
            "exported": ok,
        })

    # ── 6. 写入 manifest ──
    manifest_path = clips_dir / "clips_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] 片段清单 → {manifest_path}")

    # ── 7. 统计 ──
    exported = [m for m in manifest if m["exported"]]
    total_dur = sum(m["duration"] for m in exported)
    print(f"\n--- 完成 ---")
    print(f"导出: {len(exported)}/{len(manifest)} 个片段")
    print(f"总时长: {total_dur:.1f}s")
    print(f"目录: {clips_dir}")


# ── CLI ──
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python stepB2_clip.py <transcript.json> [--source video.mp4] [--max-clips 10]")
        print("示例: python stepB2_clip.py pipeline/output/interview/transcript.json")
        print("      python stepB2_clip.py pipeline/output/interview/transcript.json --source C:/素材/interview.mp4")
        sys.exit(1)

    t_json = Path(sys.argv[1])
    src_video = None
    max_c = 10

    # 解析可选参数
    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--source" and i + 1 < len(args):
            src_video = Path(args[i + 1]); i += 2
        elif args[i] == "--max-clips" and i + 1 < len(args):
            max_c = int(args[i + 1]); i += 2
        else:
            print(f"[ERR] 未知参数: {args[i]}")
            sys.exit(1)

    run(t_json, src_video, max_c)
