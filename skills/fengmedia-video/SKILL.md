---
name: fengmedia-video
description: FengMedia 项目制视频工厂。当用户要"做视频/出一条视频/把话题做成视频/文案+PPT+成片/视频项目"时使用。一个视频=一个项目文件夹（文案+PPT+配音+字幕+成片+QA 全在内），文案按丰羽人设三模式（默认客观）写，PPT 用 guizang-ppt-skill（瑞士风安全橙），TTS 用 edge-tts 词级时间戳，渲染走 HyperFrames，最后按人设规则自动评审 + 抽帧验收。
---

# fengmedia-video · 项目制视频工厂

正本：`~/FengMedia/skills/fengmedia-video/`（AGENTS.md 全代码铁律：代码/技能必须住在项目里）。
执行脚本：`pipeline/make_project.py`（v2）、`pipeline/shoot_slides.py`。

## 铁律（先读）

1. **一个视频 = 一个项目文件夹** `projects/<日期_主题>/`，家当全在内：
   `文案.md` / `ppt/`(index.html 网页PPT) / `cards/`(封面+幻灯截图) / `audio/`(voice.mp3+subs.srt+segments.json) / `final.mp4` / `qa/`(抽帧+review.md)
2. **PPT 用 guizang-ppt-skill**（`skills/guizang-ppt-skill/`）：风格 B 瑞士国际主义 + 安全橙主题（预设色不许自定义）。每页必须 `data-layout="Sxx"`，类名只准用模板里真实存在的（本地模板缺 h-statement/three-forces/ink-banner-full 等，用内联样式替代）；改完跑 `node skills/guizang-ppt-skill/scripts/validate-swiss-deck.mjs ppt/index.html`。
3. **字幕一句一条**：只在 。！？；断句（长句才在逗号分组，永不硬切）——`make_project.split_sentences()`。旧 `lib/subs.split_smart` 的 ≤22 字硬切已废弃，勿再用。
4. **字幕真理源 = audio/segments.json**（edge-tts `boundary="WordBoundary"` 词级时间戳映射到句）。7.2.8 版不传 boundary 默认 SentenceBoundary，会拿不到词级时间戳。
5. **成片验收唯一标准：抽帧不像 PPT、每一帧都有设计**。QA 帧 ≥5 张（片头/25%/50%/75%/片尾）亲眼过。

## 全流程

```bash
# 0) 文案（人工/半自动，按人设写，见下"文案系统"）
# 1) 一条龙（tts→cards→slides→render→review）
python pipeline/make_project.py <项目名> all
# 单步重跑: tts | cards | slides | render | review
# slides 阶段调 shoot_slides.py: deck → 1920x1080 完整页 + 1920x950 视频页(留130px字幕带)
```

- 文案.md 段内元数据（都是 `>` 开头不进口播）：`> 卡:` 一句论点、`> 卡点:` 点1；点2；点3、`> 水印:` 单字、`> 图:` photo_db 关键词（宁缺勿错配）。
- 人审真门（2026-09-09 W4 焊死）：文案想进管线必须过 `validateScript`——`# 标题` + `> 来源:` + `##`≥2 节 + 首节 `| 开场` + 末节 `| 收尾` + `> 自反方:` + 口播正文≥900 字；WebUI `PUT /projects/:name/script` 保存即回 gate 状态，`POST run` 触发 tts/cards/slides/render 前强制过门，不过直接拒绝启动。存量老文案缺 `> 自反方:` 行的，新门禁下 run 即拦（批量补或 grandfather 豁免待定）。
- 渲染分流（2026-09-09）：段首 `> kind: talk|aivideo|ppt` 或行首 `[talk]/[aivideo]/[ppt]` 即切换本段 kind，不写一律 ppt（老脚本零改动兼容）；`step3b_hypeframe.py` 按段输出 `<div class="clip" data-kind=...>` + `kind_manifest.json`（talk/aivideo 段起止清单，字幕轨不动，后期按此替换画面）。
- 溯源 lineage（Harness 规范 §2）：step1 落 `lineage.json`（event/source_assets/matching_reason/new_claims/privacy_check/publish_mode auto|ready_for_click）；人设边界命中 → needs_review + publish_mode=ready_for_click，step4 拒绝自动登记（exit 3 等人工）。
- 渲染双模式：有 `cards/slides/video/slide_XX.png`（=段数+2 张）自动走 v6 幻灯模式（幻灯占上部+墨色字幕带+整句字幕）；否则回退 v5 卡片模式。
- 成片 = HyperFrames 渲染 + voice.mp3 mux（`-c:v copy -c:a aac -shortest`）。

## 文案系统（丰羽人设，规则运行时读自 docs/01-人设/ + content/personas/ + content/quotes.md）

- **人设是宪法、语录库是快照**（2026-09-09 W1 独立）：`content/personas/objective.md（默认）+ calm.md + raging.md` 定钩子/口头禅/结尾/禁用词（`pipeline/lib/persona.py`：load_persona/check_boundary/apply_flavor，六条红线）；`content/quotes.md` 存钩子-客观/冷静/暴躁、口头禅、结尾、类比 12 条快照，step1 运行期 `load_quotes()` 按 `##` 分组读入，类比按"前缀匹配类比"取。改风格只改 quotes.md，不动人设。

- **论证层不玩梗**：claim 必须有出处（`> 来源:` 指 vault 文件）；**翻译层玩梗**；每条硬核结论后跟低认知类比，**类比不许比 claim 长**（`review` 阶段自动查）。
- 结构：钩子（第二人称/疑问）→ 2-4 刀递进（每刀=一个老话/一个 claim/一个类比）→ 收尾（互动号召"评论区挑一句"）。
- `review` 阶段输出 7 项检查：六条红线（lib/persona.py）/ 报告体黑名单（03-语言风格.md ❌列）/ 开场钩子 / 结尾互动钩子 / 类比≤claim / claim 出处 / 平均句长≤32 字。报告落 `qa/review.md`。**换人设 = 换 docs/01-人设/ 的 MD，评价标准随之变。**

## 创作理念（2026-09-05 用户定纲，最高优先级）

1. **思想性 > 娱乐性**：视频第一目标是思想，娱乐性后置（等思想性稳定再启动，见 todo）。
2. **AI 要有灵魂**：素材和工具都是现成的（人家的素材、人家的引擎都搞定了），我们的手艺是**拼得好 + 加思想**——不用 GPU、不用付费 API 也能出好东西（v6.1 用户验收"节奏/图片/语音/字幕全没问题"即为证明）。
3. **素材优先级**：**有开源用开源，有公用用公用，有人类做的不要用 AI 做的**；AI 生成的素材必须确认进入公共领域才可用。
   - 语音：edge-tts（微软免费）先用，没问题；时机成熟用户购买更好的语音 API（已入 todo）。
   - 图片：Search King 免费图源（Unsplash/Pixabay/Burst 等，可商用）+ Wikimedia Commons 公版。
   - 音乐：Wikimedia 公共领域古典录音（月光先例）或 AI 生成但明确 PD 的音乐。
4. **PPT = 总结层，字幕 = 原话层，绝不重复**：PPT 上放的是提炼后的总结（金句/关键词/结构），不是口播原文的搬运——两者重复 = 设计失败（用户点破：看 PPT 跟看字幕没区别，很怪）。每个新项目 deck 文案按此审。
5. **字号可用性红线**：大字大是对的；**小字不能小到看不见**——小屏幕（手机）上不可读 = 不可用。视频用途 deck 小字下限上调，上游新版对比后仍不够就重写模板字号体系。

## 标准方案（2026-09-06 v8 用户验收："字体大小跟图片几乎没问题"）

> **v8 八件套 = 当前最佳实践**，新项目照抄《平台杀熟》（projects/2026-09-06_平台杀熟/）：
> ①deck 从上一条片复制改内容（大字阶梯/图片槽位/中文 chrome 全内置，不碰 guizang 原模板）
> ②文案 1100~1250 字 → 成片 3 分~3 分半（1124 字实测 214.5s，含句间停顿）
> ③Wikimedia 公版配图 3-5 张 + credits.json（搜法见 fengmedia-ppt SKILL.md）
> ④场景化分层入场动画（shoot_layers + GSAP 重放）
> ⑤字幕整句 + 峰值词橙 pop + 断句 ≤34 字
> ⑥声音三件套（sidechain + loudnorm -16LUFS + whoosh）+ BGM 降噪链
> ⑦语音逐句变参：语速 +10~19% 随机、音高 ±3-4Hz 随机、句间 0.28s（去 AI 感）
> ⑧人设评审 7 项 + QA 抽帧 5 张亲眼过（看字幕同步/字号/图片/英文残留）
>
> 全流程一条命令：`python pipeline/run_all.py --project <项目名>`（2026-09-06 并轨后，
> 自动串 tts→cards→slides→render→**poster→package**→review + step8 归集；`--publish` 才走 B 站登记）。
> 每日链默认含回流嵌入（2026-09-09 焊死）：`run_all.py` 默认链与 `--full` 链均已含
> `step6_feedback.py`（B站播放/评论→topics.json 权重）+ `step7_embed.py`（fengyuwang.com 嵌入），
> 回流/嵌入自己扫全量、无需 tid，发完即有回音。
> **v9 顺手产出**：poster 阶段出三尺寸海报（16:9/9:16/1:1，pipeline/poster.py，vmin 一版缩放，
> 副题取开场第一个完整句防断半句）；package 阶段出项目本地上传包 `projects/<项目>/upload/`
> （标题/简介 280 字/标签/三封面）。**"要不要上传"是点头动作**：`step4_queue.py --project <名>`，
> 管线永不代签。

## 语音链（v8 定档，2026-09-06；本地探测 2026-09-09）

- **默认 edge-tts 晓晓**（`zh-CN-XiaoxiaoNeural`，+8% 口播感，Yunxi 回落）；**本地 IndexTTS-2 探测已写、默认关闭**：`FENGMEDIA_LOCAL_TTS=1` 且 `~/IndexTTS` + `~/local-tts/feng_local_tts.py` 都在才走本地（voice_07 默认音色，2026-09-09 已批准），失败自动回落 edge-tts。默认关的原因：8G 显存一次只跑一个大模型，开前确认无其他 GPU 任务在跑。

- **逐句合成在 synth_section()**：每句独立 edge-tts 请求（随机 rate/pitch）→ ffmpeg 解码 24k mono WAV
  → `_trim_tail()` 截尾静音（edge-tts 每段自带 ~0.6s 尾静音，不截会累计超时 30s+）
- **计时铁律：全链 WAV PCM 字节级时长，禁止用 mp3 文件头估时长**。mp3 有编码器延迟/填充帧，
  54 句累计漂移数秒 → 字幕超前语音、片尾语音被 -shortest 裁掉（v8 首跑翻车实录，修后漂移 0.002s）。
  拼装：段 PCM 直拼 → wave 写 voice.wav → 一次性 libmp3lame 编码 voice.mp3
- 词级时间戳来自原始合成流（WordBoundary），解码到 WAV 不改时间轴；段内全局 offset 在 synth_section 累加

## 成功经验（2026-09-05 用户验收：10 分 → 60 分 → v6.1 全过 → v7 场景化，好在哪就固化哪）

> 验收记录：v6.1 用户原话"节奏没问题、图片没问题、语音没问题、字幕没问题，非常好"，并要求**做现在一样好，并且比它更好**。

1. **真 PPT 是质感分水岭**：guizang 版式系统（22 个登记版式 + 每页 `data-layout` + validator 校验 + 预设主题色禁自定义）让每一页"有原则"，用户原话"正儿八经的 PPT，设计的感觉不错"。反面教训：自造卡片图 ≠ PPT，没有版式纪律就是糊。
2. **字幕一句一条 + 词级时间戳同步**：断句对（。！？；）+ 同步对（WordBoundary），用户原话"非常好，已经配对了，已经正确切断了"。同步机制和断句机制是两件事，都要对。
   - **断句上限 34 字**（2026-09-06 定）：50px 字号下 40 字必溢出叠行；soft 边界在 ，、： 处断，宁多一条不叠行。
3. **项目制落盘**：文案/PPT/截图/音频/成片/QA 全在一个项目文件夹里，可回溯可续跑。旧散装资产（videos/published/audio/images 四个目录）也已迁入 projects/。
4. **配图走 Wikimedia Commons 公版图**：API 免 key，`srnamespace=6` 搜文件，`prop=imageinfo` 拿直链+授权。公版古画（如《清明上河图》）与主题硬合照；CC BY-SA 的实拍（如算盘）作"证据块"并写 caption 署名。图片是证据块不是装饰。
5. **v7 六问题一版修**（2026-09-06）：①deck 文字改总结层（金句/结构，绝不照抄口播，用户点破"PPT跟字幕没区别"）②小字整体上调一档（meta 14→19px、正文 16-18→21-23px；deck 渲染 1920×1080 时 vw 项主导，改 px 下限没用要改 vw）③场景化=shoot_layers 分层截图（底图+[data-anim]逐元素透明 PNG+manifest 坐标），composition 用 GSAP 重放入场（stagger 0.12s, y:26）④字幕峰值词 ACCENT_WORDS 表命中→橙 span+scale1.35 pop ⑤声音三件套进 stage_render：sidechaincompress(BGM 被人声闪避)+loudnorm -16LUFS+whoosh 转场层 ⑥三页补 Wikimedia 证据块（围棋/胡同/郑燮竹石图）。
6. **BGM 用户点曲就给曲**：德彪西《月光》用 Commons 公版录音（Debussy 1918 年逝世，作品与合格录音均公版），放 `proj/bgm/`，render 自动 -15dB 混入、首尾 2s 淡入淡出。

## 踩坑实录（勿重蹈）

1. **HyperFrames 渲染器会重挂 .clip 子节点**：GSAP 够不到 clip 内元素 → 动画元素全部放 clip 外，clip 只留一个全片长空 marker。
2. **stage_render 重新 parse 文案会丢 t0/dur**：必须从 segments.json 重建每段起止（v2 已内置）。
3. **黑屏三连**根因即上条（段落没写进 HTML，grep `id="c0"` 验证）。
4. 截图 PPT 前隐藏 `#nav/#hint`、开 `body.low-power`（静态终态），先点导航圆点再隐藏 UI（顺序反了 playwright 死等）。
5. 本地模板 dot-mat/ring-mat 非绝对定位，会挤乱版式 → 内联补 `position:absolute`。
6. Windows 一律 `encoding="utf-8"`；渲染卡住先查 tools/vids/index.html 是否本项目的（多项目共用 vids/ 目录）。
7. **幻灯截图是 low-power 静态终态**，deck 自带的 GSAP 入场动画会被拍掉 → v7 已解：shoot_layers 把每个入场元素抠成透明 PNG，合成层重放（等效真·入场动画且可 scrub）。
8. Playwright evaluate 只收单参数（数组解构）；shoot_layers 拍完每页必须恢复 #nav 显示，否则下页点击超时。
9. **hyperframes render 字体报错是偶发抖动**（FONT_ALIAS_MAP/@font-face 提示，stderr 截断）：同样的 composition 重试即过，连跑两项目时失败会出现在任意一个上——渲染失败先原样重跑一次再排查。
10. **PPT 幻灯禁止 Ken Burns 缓放**（scale 1.04→1.1 那种）：照片底可以用，幻灯是"页面"，缓放会像截图糊了，用户明确差评。
11. **逐句 TTS 三坑（v8 实录）**：①mp3 头估时长累计漂移（见"语音链"铁律）②edge-tts 每段自带 ~0.6s 尾静音 ③拼接的静音段采样率必须与语音一致（24k mono），48k 静音混拼在某些解码器下时长错乱。
12. **deck 大改字号/图片后必须重截 layers**（shoot_slides 三连：1080 完整页 + 950 视频页 + layers），composition 的分层坐标来自 manifest.json，deck 改了不重截 = 动画元素错位。

## 语音研究结论（2026-09-06 实验室 projects/_voice_lab/）

- **3 分钟时长标定**：+8% 语速下 0.15s/字 → 3 分钟文案目标 **1150~1250 字**；语速档位只影响 ±9%，凑时长靠字数不靠调速。
- **去 AI 感路线**（A/B 样本在 _voice_lab/，待用户听后定）：edge-tts 无 SSML，但可逐句随机 rate(+0~+9%)/pitch(±3~4Hz) + 句间 0.3~0.4s 静音打断机器韵律；实现点在 stage_tts 逐句合成处。
- F5-TTS CPU 试跑仍在第三跳排队（torch CPU 下载量大，单独排期）。

## 待接（入 todo，路线图见 docs/09-开源生态/03-AI视频生态调研.md）

第一跳（零硬件门槛）：~~deck 场景化~~、~~声音三件套~~、~~字幕峰值词~~、~~PPT 总结层+字号~~、~~公版配图~~ —— v7 已全部落地（2026-09-06，评审 8 项 PASS，待用户验收）。剩余：guizang 上游新版字号对比。第三跳（等 GPU）：GPT-SoVITS / CosyVoice2 / IndexTTS2 配音、FLUX 生图、ACE-Step 自制 BGM。配图方法论：Wikimedia Commons 公版（API 免 key 已打通）+ Search King 免费图源（`scraper.py "关键词" --free -n 20 --download -o 目录`，Unsplash/Pixabay/Burst 实测可用）。
第二跳事实锚（2026-09-09）：vault 盘不在本机时回落 `assets/authorized/site_essays/` 44 篇授权文章（step1 LOCAL_ESSAYS），事实锚不断。

**guizang 上游跟进**：上游 `op7418/guizang-ppt-skill` 活跃（25.7k★，2026-08-07 仍有 push，未归档）——定期拉新版对比，重点看**字号体系/小字下限**是否改进（本地版小字在小屏不可读，用户已点名）；上游改不动就重写本地模板字号体系（视频专用大字版）。
