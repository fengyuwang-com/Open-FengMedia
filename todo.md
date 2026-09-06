# FengMedia 任务台账（只记未做——做完即删，2026-09-05 丰林规则）

> 总纲：思想性 > 娱乐性；AI 要有灵魂；有开源用开源、有公用用公用、有人类做的不要用 AI 做的；素材全是现成的，我们拼得好 + 加思想。路线依据 docs/09-开源生态/03-AI视频生态调研.md。

## P0 零Key纯GUI计划执行（2026-09-07，按 docs/webui/零Key纯GUI计划.md）

- [x] 第一批 P0：F1/F4 Prompt 工坊页（/prompt+侧栏入口+四件套交互）+ B1/B4/C1/D1/D2 模板与贴回校验器
- [x] 第二批 P1：A2 批量出稿 + B2/B3/B5/C2/C3/D3/D4 模板 + F3 贴回历史留痕
- [x] 第三批 P2：A3/A4/B6/D5/D6/D7/E1/E2/E3 模板（F5 老 harness 未动）
- [x] 实战验收：《吃亏是福》两处类比 WARN 修掉，评审 7 项全 PASS，成片已重渲同步
- [x] 零回归：12 页 200 + /draft 出稿贴回 400 拦截 + run_all 单项目全阶段冒烟 exit=0

## P0 v7.2 反馈（2026-09-06 用户第二轮验收）

- [x] 撤掉图源子任务（用户：简单，不急）
- [x] 小字接近标题：deck 小字整体再抬一大档（正文≈标题 40%），字幕 44→50px
- [x] Fork 自己的 PPT Skill：skills/fengmedia-ppt（视频专用：大字体系/无证书caption/图片大排版规则），摆脱对 guizang 原版做视频的错配
- [x] PPT 上移除一切 CC BY/证书类 caption；授权信息落 ppt/assets/credits.json
- [x] 图片排版：图片要大（空白区配大图/人像不能缩成小条），图与字不重叠
- [x] 梳理"剧本"环节：管线现状=文案.md(口播)+deck+评审，**没有分镜/剧本层**。用户在 vault 见到的"剧本一样的东西"应指 vault 成稿本身。建议新增：文案.md 每节加 `> 镜头: 开场钩子|特写|证据图|金句` 分镜字段，场景化合成按镜头排动画（待用户点头再动工）

## P0 v7.1 反馈修复（2026-09-06 用户验收 v7：动画定为标准方案）

> 验收结论：视觉"已经还可以"、动画"非常好，保持作为标准方案"；遗留四点→v7.1。

- [ ] 字再大一档：字幕 38px→44px+，deck 正文 vw 项再抬（用户连续两轮提字太小）
- [ ] PPT 切页与口播对拍：口播还在讲上一页时下一页已切出——核查 segments.json 段边界 vs 场景切换时刻，切页必须严格=本段第一句开始
- [ ] BGM 海浪声：月光 1905 老录音底噪（炒豆声/隆隆声），afftdn 降噪+highpass 或换更干净公版录音
- [ ] 换新话题做 3 分钟标准长度视频（78s 样片不代表主力时长；话题从 vault 自媒体话题库挑新的）
- [x] guizang 上游新版字号对比——本地方案两轮加字号后已可用，关闭（若上游重写模板再回头比）

## P0 v7.3 反馈（2026-09-06 用户第三轮验收）

- [x] PPT chrome 净化：右上角"SS"删、日期删、"丰林 · F"的 F 删（用户看不懂的元素一律不要）
- [x] 字幕长句拆分：soft_cap 42→34（50px 字号下 40 字必溢出），soft 边界在 ，、：处断
- [x] meta 级小字再抬：30→34px（"奖励预测误差 RPE"那行仍偏小）
- [x] 规范固化进 fengmedia-ppt SKILL.md（chrome 规范/字幕断句规范）
- [x] v8 究极计划: 字号抬档/图片放大/英文废话清扫(两老deck+skill阶梯)+语音逐句变参+新项目《平台杀熟》209.6s成片(2026-09-06)
- [ ] 分镜层（>镜头: 字段）待用户点头后设计

## P0 视频专项（v7.1 已完成）

### 第一跳 · 零硬件门槛（用户已批准，接着干）
- [x] deck 场景化进视频：guizang 每页作 HyperFrames scene composition（各自注册 paused timeline），入场动画真实播放，字幕带改 overlay 层（收益最大的一刀）
- [x] PPT 总结层改造 + 字号体系修正（与场景化同批做）：deck 文字=提炼总结（金句/关键词/结构），绝不与口播原文重复（用户点破的根本问题）；小字下限上调，小屏可读
- [ ] guizang 上游新版对比：上游活跃（op7418/guizang-ppt-skill，25.7k★，2026-08-07 push）——拉新版看字号/版式改进，好用就升级本地副本；改不动就重写视频专用大字模板（并入上条）
- [x] 声音三件套：BGM sidechain 自动闪避 + 成片 loudnorm（-16 LUFS）+ SFX 层（media-use 自带 19 文件本地 SFX 库 → pipeline/sfx/）
- [x] 字幕峰值词：每段挑 1 个重点词，accent 橙色 + 放大 pop（embedded-captions 的 rail 模型参考）

### 第二跳 · 小改造
- [ ] Search King 图源接入管线：`> 图:` 字段接 `scraper.py "关键词" --free -n 20 --download -o ppt/assets`（Unsplash/Pixabay/Burst 实测已通）
- [ ] Pexels key 接入（MPT 缺口，图源质量升级）
- [ ] 文案系统自动化（W1）：step1 生成链接上人设两文档 + 语录库 + vault 论点
- [x] 文案打磨：两处「类比>claim」WARN 已修（v7 评审 8 项全 PASS，2026-09-06）

### 第三跳 · 等条件
- [ ] 语音双轨：a) 时机成熟**用户购买好语音 API**（用户出资，勿自行接付费 API）；b) 等 GPU：GPT-SoVITS 暴躁音色克隆 / CosyVoice2·IndexTTS2 本地情感配音（8GB+ 显存）；c) 低门槛小步：F5-TTS CPU 试跑
- [ ] 生图/生乐/生视频等 GPU 解锁：FLUX·SD 配图、ACE-Step 1.5 自制 BGM、LTX·CogVideoX B-roll

### 系统并行
- [ ] photo_db 图片库扩容 + 关键词精度（纯照片型项目仍需要）
- [x] 旧 16-step 流水线与项目制并轨：step8_flatten 适配 projects/、run_all 接 make_project、step4/5 认项目夹（2026-09-06 双轨改造完成，冒烟通过）

## P1 系统与增长

- [ ] 娱乐性增强（思想性稳定后启动）：动效密度 / 节奏变化 / 趣味包装
- [ ] W2 视觉体系化遗留：多平台尺寸海报（9:16 / 1:1）、封面自动化（视频帧→Poster）
- [x] v9 管线闭环：poster（三尺寸海报）+ package（项目本地上传包）两阶段并进 make_project/run_all，"要不要上传"=step4 点头动作（2026-09-06）
- [ ] W4 WebUI 3.0 进行中：后端 JobQueue+项目API 已完成并验证；前端驾驶舱/项目详情/发布台三页已完成（EJS+原生JS，2026-09-05，tsc 过、23458 验证四页 200），选题库立项页未做 → AI 人审闸门未做；策划案 docs/06-编程/04-一条龙管线与WebUI策划.md
- [ ] Harness 安全链路首次联调：config/harness.local.json 密钥 + 发布总开关（密钥只进本地环境变量/忽略配置，不入库不入文档）
- [x] 文档漂移 5 处修正：plan.md 旧 AI 边界 / 脚本清单计数 / MPT 许可证两说 / 里程碑数字 / PRD 状态（2026-09-06 完成：plan.md:145、03-清单+00-目录计数14→16并补step3c行、05-MPT规范+step3c+CLAUDE.md GPL→MIT、03-增长里程碑加现状基线、PRD 状态改实况）
- [ ] 运营启动：step0 定时 + queue 流转 + step6 数据回流 + 周复盘（等视频质量稳定后开）
- [ ] MPT 缺口：pexels key、LLM 代理 15721、msyh.ttc 字体、批量档

## P2 远期（排队不动）

- [ ] VRM 虚拟形象（等 VRoid Studio）
- [ ] B 线部署实装：faster-whisper 转写 + 高光剪辑跑通真实素材
- [ ] 发布排程：B站/抖音优先自动化，YouTube 英语主音轨+中文字幕待发布包；发布总开关开启才自动
- [ ] 数字分身观点溯源规则落地：每条自动内容关联丰林既有材料/事件研究证据
- [ ] 统一数据分析看板；MediaCrawler 接入选题流；Wechatsync 图文同步；Dify 私有中台
- [ ] 文档补洞 7 篇：热点追踪 / 三平台运营 / MediaCrawler·social-auto-upload 配置 / 项目集成
- [ ] 处置 SeekMoney-ai 残留目录（可删）
