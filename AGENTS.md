# FengMedia 项目级 AGENTS.md

> 本文件约定 FengMedia 的资产归属与技能同步规则（2026-09-05 丰羽口谕入档）。
> 2026-09-05 二增：创作理念与素材纪律（v6.1 验收全过后定纲）。
> 文档纪律：入口 AGENTS.md（本文件）+ 地图 docs/00-目录.md + 宪法 docs/10-永续系统总纲.md + 滚动 todo.md（只记未做）+ ai-feng/docs/05-里程碑与验收.md（AI 丰羽线）+ FENGMEM.md（滚动记忆）；根只留 AGENTS/README/todo/FENGMEM/plan，活文档完工即归档。
> 防复胖锁：自有 md 超 50K 或 500 行即拆或归档（skills/ 搬入区豁免）；纯搬运用 `git mv` 单独提交。
> ⚠️ **分支与机器：`nvidia-gpu` 分支 = NVIDIA GPU 电脑，只做 GPU 算力相关改动；`LT` 分支 = LT 电脑，做 LT 对应工作。各机器只改自己分支，非 GPU 内容不在 GPU 电脑做，小改动不合并 master。**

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
| 音乐 | Wikimedia 公共领域古典录音 → `proj/bgm/` 自动混入；**原创配乐另开音乐家线 fengmusician**（AMT 真主题续写+ritornello 曲式+GUGS 管弦配器 v1-v4，本地 fluidsynth 渲染零成本） | ✅ 双路打通（录音先例月光；作曲线 2026-09-13 丰羽泪流验收，经验总结 `docs/06-编程/14-音乐线经验总结.md`） |
| 语音 | **本地 IndexTTS-2**（`~/IndexTTS`，声音克隆+情感控制，8GB 显存可跑）经 `~/local-tts/feng_local_tts.py` 产出 FengMedia 同构格式；edge-tts 晓晓保留为回落方案 | ✅ 本地版已验证（2026-09-07），规范见 `docs/06-编程/07-本地AI算力层接入规范.md` |
| 音效 | skills/media-use 自带 19 文件本地 SFX 库 | ⏳ 待接入 |
| 生图/生视频/生音乐 | 本地生图 Illustrious-XL（动漫SDXL，`~/imggen`，部署中）；生视频候选 Wan2.2-TI2V-5B（8GB 可跑，未部署）；发布会式视频形态全本地映射：`docs/06-编程/08-发布会式视频链路.md` | 🔶 部署中 |
| 数字人 | 本地 MuseTalk 1.5（`~/MuseTalk`，实拍底板+换嘴，12s/21s 已验证）；动漫立绘路线验证中 | ✅ 真人路线已验证 |

用法详见 `docs/05-工具链/01-工具清单.md` 素材搜罗节。

## 全代码铁律

**本项目是全代码项目：任何被本系统依赖的代码、脚本、Skill、模板，必须以文件形式搬进本仓库，不允许只存在于仓库外。**

- 本机 `~/.claude/skills/` 是技能母库；FengMedia 用到的媒体类技能已整体并入 `skills/`（含全部代码与模板）。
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
  `~/FengASNI/Profiles/FengAir/Skills/Inventory.md`，Managed 安装走 junction。
- 母库里与媒体无关的技能（alpha-*/futu/business/ios 等）不搬，留在母库。

## 做事原则（丰羽口谕 2026-09-09：默认不跑回归）

- 用户没有明确要求时，任何情况下都不跑回归测试（含 push 前后、改完代码后）；只有用户明确说“跑回归/跑测试”才跑。
- push 本身不触发测试；需要验证时先问用户，不擅自起回归脚本、测试服务或全量验证。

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
