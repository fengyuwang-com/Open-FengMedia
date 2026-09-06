---
name: king
description: King — 开源搜索工具。`--search --backend lite` 纯HTTP快搜，`--read` 并行读网页。
triggers:
  - search
  - king
  - 搜索
  - 搜
  - look up
  - research
  - 调研
  - 查找
---

# Search King

同级目录下 `scraper.py`，Python 标准库即可运行。

## 搜索

```bash
# 快搜 — DuckDuckGo Lite，纯 HTTP，不开浏览器
python scraper.py --search "关键词" --backend lite

# 深度搜 — 6 引擎并行，Playwright 浏览器（默认 headless，加 --show 弹窗）
python scraper.py --search "关键词"

# 显示浏览器窗口
python scraper.py --search "关键词" --show

# 反检测搜 — CloakBrowser 模式，过 Cloudflare/Bing/Brave 反爬
pip install cloakbrowser          # 首次需要安装（~200MB 二进制自动下载）
python scraper.py --search "关键词" --backend cloak
```

## 读网页（并行）

```bash
# 单个（headless，默认不弹窗）
python scraper.py --read "https://example.com"

# 手动模式：你浏览我提取（适用于验证码等场景）
python scraper.py --read "https://example.com" --backend manual

# 多个（headless 并行，不弹窗口）
python scraper.py --read "https://a.com" "https://b.com" "https://c.com"

# 反检测读 — 过 Cloudflare/GitHub 等验证
pip install cloakbrowser
python scraper.py --read "https://github.com/user/repo" --backend cloak
```

## 搜图

```bash
# 默认搜图，可选 --backend edge|chromium
python scraper.py "关键词"

# 显示浏览器窗口
python scraper.py "关键词" --show
```
