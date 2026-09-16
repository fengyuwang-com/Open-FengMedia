# FengMedia — 丰羽 Marketing Hub

## 这是什么

丰羽的完整内容营销系统：**选题 → 生产 → 发布 → 受众 → 数据回流** 闭环全自动。
A线（AI全自动出片）+ B线（人主AI辅剪辑），打通 FengOffice（CRM + Newsletter）+ fengyuwang.com。

## 项目地图

```
FengMedia/
├── CLAUDE.md              ← 入口（这个文件）
├── plan.md                ← 整体增长计划
├── daily-run.bat          ← 一键全自动（Windows 任务计划调用）
│
├── videos/                ← ★成品视频（演示只开这个）
├── images/                ← ★封面+信息卡
├── scripts/               ← ★口播稿
├── audio/                 ← ★配音（歌单不入库）
├── published/             ← ★发布记录
│   （★ = 傻瓜文件夹，step8_flatten.py 从 pipeline/output 镜像，规范见 docs/06-编程/06-傻瓜文件夹规范.md）
│
├── pipeline/              ← 核心流水线（构建缓存 output/{tid}/ 不对外）
│   ├── run_all.py         ← 总编排器（…→step3→step8_flatten→step4→step5→step7）
│   ├── step0_crawl.py     ← [A线] 选题爬取（MediaCrawler → topics.json）
│   ├── step1_script.py    ← [A线] 脚本生成（800-1500字口播稿）
│   ├── step1b_images.py   ← [A线] 配图生成（Pillow 6种信息卡）
│   ├── step2_tts.py       ← [A线] 语音合成（Edge-TTS 晓晓）
│   ├── step2b_viseme.py   ← [A线] VRM 口型数据
│   ├── step2c_avatar.py   ← [A线] VRM 虚拟形象（待VRoid）
│   ├── step3_render.py    ← [A线] 成片渲染（ffmpeg，兜底路线）
│   ├── step3b_hypeframe.py← [A线] 分层渲染（HyperFrames，主路线）
│   ├── step8_flatten.py   ← [A线] 傻瓜镜像（output → videos/images/scripts/audio/published）
│   ├── step4_queue.py     ← [A线] 发布登记（封面+upload_data.json）
│   ├── step5_publish.py   ← [A线] 自动发布（B站 + Newsletter）
│   ├── step6_feedback.py  ← 数据回流（B站播放→选题权重）
│   ├── step7_embed.py     ← 网站嵌入（fengyuwang.com，未端到端验证）
│   ├── stepB1_transcribe.py  ← [B线] 语音转文字（faster-whisper）
│   ├── stepB2_clip.py     ← [B线] 高光剪辑（关键词打分+滑窗+字幕）
│   └── output/            ← 构建缓存（每期一个 tid 子目录，不对外）
│
├── webui/                 ← 首页单页三按钮（localhost:23457，PRD v0.2）
│   ├── 1.写文案 / 2.做视频 / 3.发布 + videos/画廊
│   └── ▶高级（折叠）：流水线/视频产出/日历/选题库/打卡/Harness
│
├── tools/                 ← 媒体工具统一入口
│   ├── social-auto-upload/  ← 全平台自动发布（B站已验证）
│   ├── vids/                ← HyperFrames + VRM avatar composition
│   └── mediacrawler/        ← 选题爬虫
│
├── docs/                  ← 知识库（改代码先看 06-编程/03登记表+04Harness规范）
└── content/               ← 内容管理
    ├── queue/             ← 待发布队列
    └── published/         ← 已发布存档
```

> MoneyPrinterTurbo（竖屏批量渲染引擎）在仓库外独立部署 `~/MoneyPrinterTurbo`（MIT 许可，隔离部署只走HTTP API），
> 接入规范见 `docs/06-编程/05-MPT接入规范.md`。零成本链路已验证（自带文案+本地图+Edge晓晓→9:16竖屏）。

> **本地 AI 算力层**（2026-09-07 新增，仓库外独立部署）：IndexTTS-2 语音合成/克隆（`~/IndexTTS`，已验证，voice_07 默认音色 2026-09-09 已批准）、
> MuseTalk 1.5 数字人对口型（`~/MuseTalk`，已验证，动漫立绘支线验证中）、local-tts 适配层（`~/local-tts`，产出与
> stage_tts 同构）、imggen 动漫文生图（`~/imggen`，Illustrious-XL 部署中）、Search King 搜图（`~/Super-Invincible-Search-King`）。
> 丰羽新机 RTX 3070 8GB 可跑，替换旧机"无 GPU"限制。**8GB 显存一次只跑一个大模型，uv 操作必须串行。**
> 接入规范/权重下载/已知坑：**`docs/06-编程/07-本地AI算力层接入规范.md`**（改 TTS/数字人/生图相关代码前必读）。edge-tts 保留为回落方案。

## Marketing System 架构（跨项目打通）

```
选题（MediaCrawler + 数据回流权重）
  ↓
生产（A线: 脚本→配图→TTS→成片 | B线: 转写→剪辑）
  ↓
发布队列（WebUI 日历页一屏看）
  ↓
分发：B站(social-auto-upload) + Newsletter(Listmonk via FengOffice) + 网站(fengyuwang.com)
  ↓
受众：Twenty CRM（FengOffice）联系人管理
  ↓
数据回流：B站播放/点赞/评论 → step6 → 选题权重加权
```

> **打通的项目**：FengOffice（CRM + Listmonk Newsletter + fengmail 7邮箱）· fengyuwang.com（三语网站+博客）· FengInvest（内容源之一）

## Docker 服务（需要时手动开）

Newsletter 和 CRM 需要 Docker。不用时关掉，用时手动开：

```bash
# 启动
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/FengProj/FengOffice/newsletter && docker compose up -d"
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/FengProj/FengOffice && docker compose up -d"

# 关闭
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/FengProj/FengOffice/newsletter && docker compose down"
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/FengProj/FengOffice && docker compose down"

# 查看状态
wsl -d Ubuntu-24.04 -- bash -c "docker ps"
```

- **Listmonk**（Newsletter）：http://localhost:9000 · 账号 admin / <你的口令>
- **Twenty CRM**：http://localhost:3002

> 没开 Docker 时，A线视频生成+B站发布照常跑，只是 Newsletter 自动跳过。

## 快速入口

| 需求 | 去读 |
|------|------|
| 我是谁？ | `docs/01-人设/01-核心定位.md` |
| 暴躁模式怎么玩？ | `docs/08-暴躁模式工作坊/01-激活方法.md` |
| 今天讲什么？ | Obsidian vault `创业/自媒体话题/`（53篇成稿）+ `docs/02-主题/02-话题库.md`（草稿） |
| 我的想法/经验在哪？ | Obsidian vault：`~/FengVault`（skill: obsidian-vault） |
| 视频怎么拍？ | `docs/03-内容/02-脚本结构.md` |
| **A线/B线流水线** | **`pipeline/` 目录 + WebUI `/pipeline` 页** |
| **视频产出** | **WebUI `/videos` 页** |
| 用哪些工具？ | `docs/05-工具链/01-工具清单.md` |
| 每天做什么？ | `docs/07-运营/01-日周月SOP.md` |
| 项目怎么接进来？ | `docs/06-编程/01-仓库地图.md` |

## Skill 指令

| 命令 | 作用 | 文件 |
|------|------|------|
| `/rage-mode` | 进入暴躁状态，帮你激活 | `skills/暴躁模式.md` |
| `/fetch-topics` | 跑 MediaCrawler 找热点 | `skills/选题.md` |
| `/publish` | 全平台分发 | `skills/发布.md` |
| `/review` | 数据复盘 | `skills/内容复盘.md` |
| `/brainstorm` | 灵感碰撞 | `skills/话题灵感.md` |

## 安全规则

- **账号是核心资产**。任何操作都要考虑会不会伤号
- AI 不替代你的表达，只帮你提效
- 所有内容最终沉淀到 fengyuwang.com
