#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia — BGM 混音器

为视频自动添加背景音乐 + 情绪匹配。
用 pydub 分析 TTS 节奏，ffmpeg 混音。

依赖: pip install pydub
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent.parent

# BGM 库（按情绪分类）
BGM_DIR = BASE / "pipeline" / "bgm"
BGM_CATEGORIES = {
    "tense": ["tense_01.mp3", "tense_02.mp3"],      # 紧张/悬疑
    "inspire": ["inspire_01.mp3", "inspire_02.mp3"],  # 激励/积极
    "calm": ["calm_01.mp3", "calm_02.mp3"],           # 冷静/思考
    "dramatic": ["dramatic_01.mp3"],                  # 戏剧/冲突
}

# 脚本情绪关键词
MOOD_KEYWORDS = {
    "dramatic": ["真相", "秘密", "内幕", "震惊", "血亏", "暴富", "割韭菜", "死"],
    "tense": ["失败", "危机", "风险", "警告", "千万", "不能", "不会"],
    "inspire": ["成功", "增长", "突破", "创新", "机会", "未来", "增长"],
    "calm": ["分析", "数据", "研究", "对比", "逻辑", "框架", "模型"],
}


def detect_mood(script_text: str) -> str:
    """从脚本检测情绪基调。"""
    scores = {mood: 0 for mood in MOOD_KEYWORDS}
    for mood, keywords in MOOD_KEYWORDS.items():
        for kw in keywords:
            scores[mood] += script_text.count(kw)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "calm"


def get_bgm_file(mood: str) -> Path | None:
    """获取对应情绪的 BGM 文件。"""
    # 先检查本地 BGM 目录
    if BGM_DIR.exists():
        candidates = BGM_CATEGORIES.get(mood, [])
        for name in candidates:
            f = BGM_DIR / name
            if f.exists():
                return f
        # 任意可用的 BGM
        for f in BGM_DIR.glob("*.mp3"):
            return f
    return None


def create_silence(duration_ms: int, output: Path) -> bool:
    """用 ffmpeg 生成静音文件。"""
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono",
        "-t", f"{duration_ms / 1000:.2f}",
        "-c:a", "libmp3lame", "-b:a", "128k",
        str(output),
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=10)
    return r.returncode == 0


def mix_audio(voice_path: Path, output_path: Path, bgm_path: Path | None = None,
              bgm_volume: float = -18.0, fade_ms: int = 2000) -> bool:
    """混音: TTS人声 + BGM背景音乐。
    bgm_volume: BGM 相对人声的增益（dB），-18 表示 BGM 比人声低 18dB
    """
    if not bgm_path or not bgm_path.exists():
        # 没有 BGM，直接复制人声
        import shutil
        shutil.copy2(voice_path, output_path)
        return True

    # 获取人声时长
    probe = subprocess.run(
        ["ffmpeg", "-i", str(voice_path), "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    import re
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", probe.stderr)
    if not m:
        import shutil
        shutil.copy2(voice_path, output_path)
        return True
    duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

    # ffmpeg 混音: 人声 + BGM（循环BGM到人声长度，淡入淡出）
    cmd = [
        "ffmpeg", "-y",
        "-i", str(voice_path),
        "-stream_loop", "-1", "-i", str(bgm_path),
        "-filter_complex",
        f"[1:a]volume={bgm_volume}dB,afade=t=in:d=2,afade=t=out:st={duration-2}:d=2[bg];"
        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=3[out]",
        "-map", "[out]",
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(output_path),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if r.returncode != 0:
        print(f"  [WARN] ffmpeg mix failed: {r.stderr[-200:]}")
        import shutil
        shutil.copy2(voice_path, output_path)
        return False
    return True


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("用法: python bgm_mixer.py <voice.mp3> <output.mp3> [script.txt]")
        sys.exit(1)
    voice = Path(sys.argv[1])
    output = Path(sys.argv[2])
    script_text = ""
    if len(sys.argv) > 3:
        script_text = Path(sys.argv[3]).read_text(encoding="utf-8")
    mood = detect_mood(script_text) if script_text else "calm"
    bgm = get_bgm_file(mood)
    print(f"情绪: {mood}, BGM: {bgm or '无'}")
    mix_audio(voice, output, bgm)
    print(f"输出: {output}")
