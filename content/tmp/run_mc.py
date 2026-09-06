# -*- coding: utf-8 -*-
"""MediaCrawler 免改源码启动器（临时，放 content/tmp/ 不入库）。

用途：本机没有 Chrome（只有 Edge / Playwright 自带 chromium），而
media_platform/*/core.py 的 launch_browser() 硬编码 channel="chrome"，
且 config.ENABLE_CDP_MODE=True 默认走 CDP 连已有浏览器。两者都没有 CLI 参数。
本启动器在运行时 monkey-patch 掉这两点，再复用 MediaCrawler 自己的 main()。

用法（在 mediacrawler 目录下运行）:
  python ../../content/tmp/run_mc.py --platform bili --type search --keywords "雷军" \
      --start 1 --lt cookie --headless true --save_data_option json --get_comment false
"""
import sys
import os

MC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "tools", "mediacrawler"))
sys.path.insert(0, MC_DIR)
os.chdir(MC_DIR)

import config  # noqa: E402

# 关键补丁 1：禁用 CDP 模式（没有正在运行的带调试端口的浏览器）
config.ENABLE_CDP_MODE = False
config.ENABLE_GET_WORDCLOUD = False

# 补丁 2：launch_browser 硬编码 channel="chrome"（本机无 Chrome）→ 去掉该参数，
# 用 Playwright 自带 chromium；同时把 persistent user_data_dir 指到 mediacrawler/browser_data/
from playwright.async_api import BrowserType  # noqa: E402

_orig_launch_persistent = BrowserType.launch_persistent_context


async def _patched_launch_persistent(self, user_data_dir=None, **kwargs):
    kwargs.pop("channel", None)  # 无 Chrome，去掉 channel 用自带 chromium
    if user_data_dir is not None and "browser_data" in str(user_data_dir):
        os.makedirs(user_data_dir, exist_ok=True)
    return await _orig_launch_persistent(self, user_data_dir=user_data_dir, **kwargs)


BrowserType.launch_persistent_context = _patched_launch_persistent


async def _amain():
    import main as mc_main  # noqa: E402
    await mc_main.main()


if __name__ == "__main__":
    from tools.app_runner import run  # noqa: E402
    run(_amain, None, cleanup_timeout_seconds=15.0)
