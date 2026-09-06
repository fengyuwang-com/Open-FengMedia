# FengMedia 项目级 AGENTS.md

> 本文件约定 FengMedia 的资产归属与技能同步规则（2026-09-05 丰林口谕入档）。
> 2026-09-05 二增：创作理念与素材纪律（v6.1 验收全过后定纲）。

## 创作理念（最高优先级，动任何内容前先读）

1. **思想性 > 娱乐性**：视频第一目标是思想；娱乐性等思想性稳定后再说。
2. **AI 要有灵魂**：素材、引擎都是现成的，我们的手艺 = **拼得好 + 加思想**。不用 GPU、不用付费 API 也能出好东西（v6.1 已验证）。
3. **素材优先级**：**有开源用开源，有公用用公用，有人类做的不要用 AI 做的**；AI 生成素材必须确认公共领域才可用。
4. **PPT = 总结层，字幕 = 原话层**，两者绝不重复；PPT 放提炼总结，不做口播搬运。
5. **字号可用性红线**：小字不能小到看不见，小屏不可读 = 不可用。

## 素材获取纪律（不花钱、不碰 API、不等 GPU）

| 类型 | 渠道 | 状态 |
|------|------|------|
| 图片 | Search King 免费图源（`scraper.py "关键词" --free -n 20 --download -o 目录`，Unsplash/Pixabay/Burst 可商用） | ✅ 实测可用 |
| 图片（古画/历史） | Wikimedia Commons API（免 key，直链+授权元数据） | ✅ 已打通 |
| 音乐 | Wikimedia 公共领域古典录音 → `proj/bgm/` 自动混入 | ✅ 已打通（月光先例） |
| 语音 | edge-tts 微软免费 | ✅ 现用；更好的 API 时机成熟由用户购入（todo） |
| 音效 | skills/media-use 自带 19 文件本地 SFX 库 | ⏳ 待接入 |
| 生图/生视频/生音乐 | 全部等 GPU，不做云 API | ⛔ 缓行 |

用法详见 `docs/05-工具链/01-工具清单.md` 素材搜罗节。

## 全代码铁律

**本项目是全代码项目：任何被本系统依赖的代码、脚本、Skill、模板，必须以文件形式搬进本仓库，不允许只存在于仓库外。**

- 本机 `C~/.claude/skills/` 是技能母库；FengMedia 用到的媒体类技能已整体并入 `skills/`（含全部代码与模板）。
- 新引入的外部技能/工具：先拷贝进 `skills/`（或 `tools/`），再使用；改 bug、做定制都在项目内改，改完的版本以项目为准。
- 大体积纯素材（示例视频 mp4 等）可留在磁盘但必须进 `.gitignore`，代码与文本一律入库。

## 技能同步规则（双向）

- **机器母库 → 项目**：母库有、项目没有的媒体类技能，搬进 `skills/`。已并入（2026-09-05，27 个）：
  guizang-ppt-skill、hyperframes 全家桶（core/animation/creative/keyframes/registry/cli）、
  faceless-explainer、slideshow、motion-graphics、embedded-captions、general-video、
  music-to-video、website-to-video、remotion-to-hyperframes、talking-head-recut、media-use、
  agent-reach、king、super-invincible-search-king、scrape、browse、make-pdf、
  document-generate、design-html、process-bilibili（源自 FengASNI Managed）。
- **项目 → FengASNI 总库**：项目新建的技能（如 fengmedia-publish、fengmedia-video）必须登记进
  `C~/FengASNI/Profiles/FengAir/Skills/Inventory.md`，Managed 安装走 junction。
- 母库里与媒体无关的技能（alpha-*/futu/business/ios 等）不搬，留在母库。

## 媒体技能速查（视频生产线相关）

| 技能 | 用途 |
|------|------|
| guizang-ppt-skill | 网页 PPT（杂志风/瑞士风），项目 PPT 生成主力 |
| hyperframes + hyperframes-* | 视频渲染引擎及动画/构图/关键帧知识库 |
| faceless-explainer | 无脸解说视频（A 线形态参考） |
| slideshow / motion-graphics | 幻灯片与动态图形 |
| embedded-captions / talking-head-recut | 字幕视觉 / 真人出镜包装（B 线） |
| media-use | BGM/音效/图片/TTS 素材解析（Agent Media OS） |
| music-to-video / website-to-video / general-video | 其他视频形态 |
| agent-reach / king / super-invincible-search-king / scrape / browse | 调研与抓取（选题源） |
| process-bilibili | B 站数据处理 |
