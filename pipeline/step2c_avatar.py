#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VRM 虚拟形象准备脚本

检查 VRM 模型文件是否存在，不存在则给出清晰指引。
用户需用 VRoid Studio 创建角色并导出 .vrm 文件。

用法:
  python pipeline/step2c_avatar.py         # 检查状态
  python pipeline/step2c_avatar.py t003    # 为指定选题生成口型数据
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
ASSETS = BASE / "tools" / "vids" / "assets" / "avatar"
VRM_FILE = ASSETS / "avatar.vrm"

GUIDE = """
╔══════════════════════════════════════════════════════════════╗
║           VRM 虚拟形象设置指南                              ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  1. 下载 VRoid Studio (免费):                                ║
║     https://vroid.com/en/studio                               ║
║                                                              ║
║  2. 创建你的虚拟形象:                                         ║
║     - 选择基础模型 → 调整面部/发型/服装                       ║
║     - 建议风格: 年轻男性, 商务休闲, 适合财经博主              ║
║                                                              ║
║  3. 导出 VRM 文件:                                            ║
║     File → Export → VRM 0.x                                   ║
║     保存为: {path}                                            ║
║                                                              ║
║  4. 重新运行流水线:                                           ║
║     python pipeline/run_all.py --tid <选题ID>                 ║
║                                                              ║
║  注意: 没有 VRM 模型时, 视频仍可正常生成(纯字幕+配图版)       ║
╚══════════════════════════════════════════════════════════════╝
""".format(path=str(VRM_FILE).replace("\\", "/"))


def check_status():
    """检查 VRM 模型和口型数据状态。"""
    print("=== VRM 虚拟形象状态 ===\n")
    if VRM_FILE.exists():
        size_mb = VRM_FILE.stat().st_size / 1024 / 1024
        print(f"✅ VRM 模型: {VRM_FILE.name} ({size_mb:.1f} MB)")
    else:
        print(f"❌ VRM 模型未找到: {VRM_FILE}")
        print(GUIDE)
        return False

    # 检查口型数据
    viseme_dirs = list(OUT.glob("t*/visemes.json"))
    if viseme_dirs:
        print(f"✅ 口型数据: {len(viseme_dirs)} 个选题已生成")
    else:
        print("⏳ 口型数据: 尚未生成 (运行 step2b_viseme.py)")

    # 检查 three-vrm
    node_modules = BASE / "tools" / "vids" / "node_modules" / "@pixiv" / "three-vrm"
    if node_modules.exists():
        print("✅ three-vrm: 已安装")
    else:
        print("⏳ three-vrm: 未安装 (运行 cd tools/vids && npm install)")

    # 检查 HyperFrames composition
    comp = BASE / "tools" / "vids" / "compositions" / "avatar" / "index.html"
    if comp.exists():
        print("✅ Avatar composition: 已就绪")
    else:
        print("❌ Avatar composition: 缺失")

    return VRM_FILE.exists()


def generate_viseme_placeholder(tid: str):
    """生成占位口型数据（用于测试，不需要真实 VRM 模型）。"""
    d = OUT / tid
    vis_file = d / "visemes.json"
    if vis_file.exists():
        print(f"[OK] 口型数据已存在: {vis_file}")
        return

    # 生成简单的占位数据
    visemes = []
    t = 0.0
    shapes = ["aa", "ee", "ih", "oh", "ou", "sil"]
    import random
    random.seed(hash(tid))
    for i in range(200):
        dur = random.uniform(0.05, 0.15)
        shape = shapes[i % len(shapes)]
        visemes.append({"t": round(t, 3), "d": round(dur, 3), "shape": shape})
        t += dur

    vis_file.write_text(
        json.dumps({"voice": "placeholder", "visemes": visemes}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[OK] 占位口型数据: {vis_file} ({len(visemes)} 帧)")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        tid = sys.argv[1]
        if not VRM_FILE.exists():
            print("[WARN] VRM 模型未找到, 生成占位口型数据用于测试")
        generate_viseme_placeholder(tid)
    else:
        check_status()
