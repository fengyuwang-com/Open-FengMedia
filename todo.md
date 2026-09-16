# FengMedia 任务台账（只记未做——做完即删，2026-09-05 丰羽规则）

> 总纲：思想性 > 娱乐性；AI 要有灵魂；有开源用开源、有公用用公用、有人类做的不要用 AI 做的；素材全是现成的，我们拼得好 + 加思想。路线依据 docs/09-开源生态/03-AI视频生态调研.md。
> 2026-09-10 清账（so-high-version 基线前）：历史已完成条全删；左线框 style.css 已随 3dc8b16 入库，销账。
> 基线：`so-high-version` tag。热点四域 25×4（科技/金融/市场广告/社会，社会只收钱/生意/消费，other 丢弃），详见 docs/02-主题/04-定向热点与全流程长远计划.md。
> 开源对照：docs/09-开源生态/04-打穿全链开源对照表.md（动手前先查表，禁重复造轮子）。

## P0 北极星战役：1 万封邮件 → ≥100 条真实回复（2026-09-11 丰羽口谕，规划 docs/02-主题/08，发送链路+CRM 已由丰羽打通）

- [x] 双路调研（仓库获客资产盘点 + 香港名单来源/回复率基准/PDPO 合规）→ 规划落盘 docs/02-主题/08-北极星获客战役规划.md（2026-09-11）
- [x] 五项已拍板（2026-09-11 CEO 授权 AI 拍板，落盘规划 §3）：不订阅 Sales Nav（mingluji 免费够用）/ 拆 2 新发信域+3 箱（丰羽执行注册与 DNS）/ 每箱 70 封天≈1000 封周≈10 周 / 繁体默认（双语等首波数据）/ 首批 3000 六分类各 ~500 贸易零售优先
- [ ] W1 名单工程：黄页/HKTDC/展会名录爬取+清洗管线 → 10,000 有效企业邮箱入 leads 库（只用公司名义邮箱，PDPO 口径）
  - [x] 第一增量端到端跑通（2026-09-11）：探源锁定 mingluji 香港工商名录（黄页 403 蜜罐/Cyberport 403 WAF/HKSTP API payload 未知/HKTDC SPA 均不可爬）；抓取 126 条（Electronics 分类 130 详情页）→ 清洗去重后 74 条可触达（37 公司名义邮箱 + 37 仅官网）→ leads_import_bulk.mjs dry-run 74 OK。脚本 pipeline/leads_crawl.py、pipeline/leads_clean.py、tools/leads_import_bulk.mjs；raw/cleaned 已 gitignore
  - [ ] W1 二期扩量进行中（2026-09-12 丰羽追问后拍板加速，不等首波数据）：五分类全翻页爬 mingluji（0-17 页）+Electronics 补页，冲首批 ≥3000（带邮箱 ≥1000）→ 最终 1 万；子代理后台执行中，完成后 STATS-2.md 入库
- [x] W2 送达基建备料（2026-09-12 齐）：DNS 三件套模板+预热爬坡表+DNC 自动化（已落代码无开关）+监控件+上线 runbook——08 规划 §W2 五件套；剩丰羽注册域名后照单填值
- [ ] 等丰羽：北极星案例片遴选——三封文案 CTA 都引"2 分鐘案例片"，库内无 2 分钟整片。选购指南（标题+时长）：①零预期最赚 2:49「零预期，才是最赚的玩法」最贴语境、时长最接近 ②古话经济学 1:13 最短合"唔佔你時間"话术 ③价值转换/会员卡回本/免息分期 3:26-3:37 消费主题对零售贸易商有共鸣但偏长 ④或授权 AI 从①剪 2 分钟版
- [ ] 等丰羽：注册 2 发信域+开 3 邮箱（DNS 记录模板已备 08 规划 §W2①）
- [x] W3 文案全量成稿（2026-09-12 齐）：三变体过 Route 检查器（A/B 双 pass 零禁用语）+3-7-7 四封成稿 §4.1+PDPO 声明块；剩余=案例片遴选（丰羽三选一）+变体C数字位回填（等首波数据）
- [x] W4-W5 计量与实验设计（2026-09-12 齐）：五级漏斗字段口径+回复四分类+outreach.csv 建表+首波 500 实验协议（配比/判停/哨兵）+/leads 漏斗看板 GUI 上线（tsc 零错空态实测）；剩余=首波实际发送（等域名+案例片，发送动作丰羽执行）
- [x] 变现知识层吃透（八关键词）——仓内20篇全读+外部基准双路回收，档案落盘 docs/02-主题/09-变现与商业模式知识档案.md（2026-09-11）；销售话术已对接（定价锚/Sandler三层/HKPC三障碍）
- [x] WebUI pool 崩溃修复（2026-09-12）：4135 条全量 SSR 导致浏览器死机 → /leads/pool 服务端分页（每页100）+ 筛选三件套改 GET 参数服务端过滤 + 分页条；/api/leads 加 limit、counts 改 GROUP BY 聚合；首页/ops 全表数数改 COUNT；build 零错，实测页面 3MB→233KB、恒 100 卡，防注入探针通过（未 commit）

## P0 SoHigh 全人类吸引力引擎（元任务 2026-09-10，规划 docs/02-主题/07，DoD=MISSION D1-D8）

**第 0 步：克隆与研究（2026-09-11 丰羽指令，先于此区全部条目）**
- [x] 克隆 4 项目到 SoHigh-Repos（awesome-x-articles/MediaCrawler/DailyHotApi/newsnow）+ 两路研究 + 报告 docs/09-开源生态/09-SoHigh开源克隆研究报告.md（2026-09-11）
- [x] 拍板落定（2026-09-11）：六Route分法生效；MediaCrawler 弃用，改用现成开源语料库（hf-mirror/ModelScope）
- [x] D2 routes.yaml 六卡全字段（画像/钩子/口头禅/禁用语/标杆篇目）→ content/routes.yaml
- [x] D3 大语料库：4 开源数据集入库（Zhihu-KOL 3亿字/chinese-fineweb-edu 6.4亿字(CC-BY/Apache)/zhihu_qa 1亿字/小红书笔记 304万字），纯文本≈1.05GB，INDEX/STATS 已入库（2026-09-11）
- [x] D3 65 篇按 Route 配额标注 → docs/09-开源生态/10-ROUTES精读标注.md（A28/B26/C11；R1/R2/R4/R5/R6 全达标，R3 3/5 sparse 缺2篇故事型待大语料补源，2026-09-11）
- [x] D3 写作法卡片六手法 → docs/03-内容/07-Routes写作法卡片.md（六手法总表+分Route骨架/句例/红线+D4/D5接线约定，2026-09-11）
- [x] step0 接 DailyHotApi 25源六Route分桶（d19e561 实测164条带route，降级验证通过）；newsnow 财经 fetcher 并入待 r4/r1 快讯需求时再接


**GUI 层（D6，写代码）**
- [x] /routes 路线看板页——D6（3e8202d：六卡+24格热力图+生成入口+回流空态，tsc零错，实测200；注：回归 PAGES 挂网待丰羽下次明确要求跑回归时补）

**数据层+交接层（D7/D8，等真数据）**
- [x] step6 回流带 Route 标签 + 看板 per-Route 播放分档展示——D7（2026-09-11：step1 加 --route 落 lineage/meta 不传零改动；step6 read_route_id+route_stats.json 幂等重算，加权逻辑未动；board-api loadRouteStats+routes.ejs renderBackflow 两态实测，tsc 零错；历史稿无 route_id 不计入，BV 补录后自动接通）
- [ ] 交接层：真 key 生成 ≥10 条草稿全部过检查器、停在 ready_for_click/待发箱，材料齐备交人工——D8（发布是丰羽人手把关事项，永不入 AI 计划，AI 终点线在此）

## P0 AI 丰羽聊天体（细则见 ai-feng/docs/05-里程碑与验收.md）

- [ ] P3 脱敏对外版（data/index-public/ 物理分离 + 探针 tests/test_p3_public.py）——⏸ 部署再说
- [ ] P4 声音（IndexTTS-2 克隆音色回复）+ 云端 24h 方案——⏸ 部署再说

## P0 视频专项（非 GPU 可干，GPU 冻结）

- [ ] 分镜层（>镜头: 字段）待用户点头后设计
- [ ] Pexels key 接入（MPT 缺口，图源质量升级）
- [ ] 文案 W4 缺口：topics/draft 页无人审闸门
- [ ] W4 grandfather 销账：存量项目根 .grandfather 哨兵，补自反方后删哨兵回正轨
- [ ] photo_db 图片库扩容 + 关键词精度
- [ ] step7 mkt 锚点实测（BV 错位修复已入库 4e91a4f，待丰羽定位置后实测）；step6 分档阈值拍板（草案值已常量化）
- [ ] 发布会式 step3b：talk/aivideo 素材替换执行（数字人底板冻结等 GPU）；LTX 运镜 caption 式 prompt 已实测有真实运动（orbit 首尾差 10.58、push-in 13.8 vs 静止基线 0.8，2026-09-11），幅度模板待调
- [ ] 语音/数字人/生图/VRM：voice_07 音色已批准（2026-09-09）；UVR 人声分离 ✅、ACE-Step 自制 BGM ✅（2026-09-10 修权重 NaN 后冒烟有声）、RVC 环境就绪待音色训练（07 规范 §八）
- [x] 本地音乐家管线已通：203 首巴赫圣咏 PD 谱（scores/）+ FluidSynth 2.6.0 + FluidR3 音源（MIT）+ 2 首渲染 mp3 非静音验证（产物 ~/FengMedia/fengmusician/，验收表见 docs/06-编程/12-音乐家北极星与监督协议.md，每 20 分钟 cron 监督中）
- [x] NotaGen-X 冒烟+批量初筛：批量 10 首（T=1.0 巴赫风，35s/首）+music21 自动打分（诚实结果：调性全对 3/10、干净终止式 0/10），赢家 gen02 渲染 3 版；表现力层 humanize.py（rubato+力度+断句）+Salamander 钢琴（1.27GB CC-BY）A/B 四连：bwv10 死板/有表情 × GM/钢琴（脚本已入库 tools/fengmusician/）
- [x] 北极星 v2→v3 重做（丰羽判决"全部重新弄"）：质量闸以真巴赫 203 首圣咏为基线校准（真巴赫过闸 70.4%），v2"主题整段复现≥3"被证据废除（0/203 真巴赫能过）；v3 闸 = 调性一致+终止主三和弦+中途终止式(乐句长音法)+trigram 反乱弹≥0.45；AI 40 首（batch1 T=1.0 + batch2 T=0.9）仅 gen16 过闸并渲染 output/notagen/pass_v3/gen16.mp3（234.8s/-30.6dB，待丰羽人耳终审）；工具 quality_gate_v3.py + quality_report_v3.md
- [x] 主题条件续写线首产（丰羽换招令执行）：AMT（stanford-crfm/music-medium-800k 实为 PyTorch GPT2 360M，jthickstun/anticipation 跑通 8GB 显存）真巴赫圣咏前 4 小节当主题续写 30 首 → **v3 闸 3/30 过闸（10%，纯生成时代 0-3.3% 的 3-10 倍）**；渲染 pass/amt05_bwv169(42.4s/-25.4dB)、amt15_bwv169(40.6s)、amt22_bwv11(38.2s)，8GB 关键解法=每首新子进程+fp16+CPU 采样补丁；trigram 反乱弹 0/30 失败（真主题+连贯续写直接治好 NotaGen 死因），短板转为 final_tonic 收尾（~24 fails）；未 splice 真巴赫结尾刷分（不粉饰）。代码入库 tools/fengmusician/continuation/
- [x] 回旋-主题再现线首产（丰羽判决「主旋律呢」换招）：真主题 5 次可核再现（含属调，detector sim=1.000）10/10 过硬闸，8/10 双闸全过渲染 output/ritornello/pass/（82.7-86.3s/-20.7~-22.6dB，各附再现时间轴 txt）；最佳 rit04_bwv169（A 大调：0s主调→18.6s属调→37.2/55.8/74.4s主调，收在主题自带终止式）；ritornello_check.py+流水线入库 tools/fengmusician/ritornello/；诚实短板=插段是正确音流非动机发展、再现前有 0.5s 气口、bwv266 三拍子被方格抹平
- [x] 音色重配（丰羽「这什么乐器？要钢琴和提琴」判决）：验尸 rit04 MIDI 发现四声部全 program=53（GM "Ohh Voices" 合成人声垫，根因 build_pieces.py 硬编码 PROG=53）；写 reorchestrate.py 三方案重配 rit04——钢琴（Salamander 三角）/弦乐四重奏（40/41/42/43）/小交响（弦乐+木管同度叠奏），GM 编号从 sf2 phdr 区实测反解不靠记忆；三版 84.4-84.6s（-23~-28dB）落 output/orchestra/ 待人耳挑；更大管弦乐音源许可调研后台进行中
- [ ] 音乐家线继续：回旋线二轮攻短板（插段动机约束+无缝接缝——配器工序已备好可直接用）；丰羽耳朵定宗：协奏交替版 fengmusician/output/ritornello/symphonic_tutti/ 已获「写得真好让人泪流」好评（2026-09-13），余三档 gugs_{quartet,orchestra}/、symphonic/ 降为对照；经验已总结入档 docs/06-编程/14-音乐线经验总结.md + docs/00-AI参考/02-通用迭代工作经验.md；ChatMusician 文本控制全曲调研（11 号文档二期）；监督 cron 处于 paused 态待丰羽恢复

### 🤝 音乐家线交接待办（2026-09-12 快照，接手者照此干）
- 断点现状：链路全绿；v3 巴赫校准闸已定版（真圣咏 203 首过闸 70.4%，AI 40 首仅 gen16 过 1）；唯一过闸产物 `output/notagen/pass_v3/gen16.mp3` 待人耳终审。
- 接手第一步：查 `/d/FengProj/FengMedia/fengmusician/SUPERVISION.log` 尾部 + `nvidia-smi` 确认 GPU 空闲 + 看闸是否已产出新过闸曲（pass_v3/ 目录）。
- 待办优先级：①丰羽恢复监督 cron（当前 paused，恢复启用只能在 ZCode 界面操作，会话内无法恢复）；②丰羽人耳听 gen16.mp3 判过/废（机检≠巴赫，终审权在人）；③【已执行 2026-09-13】Anticipatory MT 续写线已跑通并首产 3/30 过闸（见上条销账），转为主力产线；④ChatMusician 文本控制调研（二期）。
- 关键路径：引擎唯一物理目录 = 仓库内 `~/FengMedia/fengmusician/`（13G 二进制整目录 gitignore；原外部 junction 已删；自有代码以 `tools/fengmusician/` 入库版为准）。闸工具 `quality_gate_v3.py`（校准报告 quality_report_v3.md / CALIBRATION.log）；量产脚本与 venv `notagen/.venv`（torch cu121+music21）+ `notagen/batch2/batch_generate.py` 模式可复用；batch1 ABC 在 `output/notagen/batch/`、batch2 在 `notagen/batch2/`。
- 纪律重申：0 过闸不渲染不交付、不许 ALL GREEN；降标准须先在 203 首圣咏重新标定；GPU 一次一任务；不跑回归。

## P1 系统与增长

- [ ] 生产闭环回流端到端：#1/#3BV 等丰羽从创作中心顺手抄回登记；t003/t006 无真成片待 GPU
- [ ] 无人值守 7 天连跑实测（Windows 计划任务 run_all --full；先登记当前 B 站 cookie 有效期）
- [ ] 多平台分发开张（抖音/小红书/视频号/YouTube 逐平台扫码补 cookie，需丰羽亲手一次）
- [ ] 私域承接零到一（承接话术 + 私信自动回复 + Listmonk Newsletter + fengyuwang.com 沉淀页 + 社群入口）
- [ ] 获客路线·意向池剩余：对口池登录态（小红书/领英/抖音扫码）+ MediaCrawler 定时扫（同一批解决）
- [ ] 获客路线·signals 真实写库导入（leads-import.mjs 已入库，dry-run 489 条验证过，待丰羽点头才真写）
- [ ] 获客路线·待发箱（起草不发送，丰羽逐条点头）/ 有限触达（等意向池/待发箱水温+丰羽点头）
- [ ] 爆款率验证（连发 10 条，目标≥1 条万播；评论互动率>3%）
- [ ] 单写铁律：同一时间只许一个 AI 动管线/索引，动手前 tasklist 查活
- [ ] 看门狗与告警（开机自启 + 30 分钟自恢复 + 失败告警到丰羽手机；与 step0 定时同一批落地）
- [ ] Harness 真链路跑一遍（开浏览器动真发布，等丰羽点头）
- [ ] B 线部署实装（faster-whisper 转写 + 高光剪辑跑通真实素材）
- [ ] queue 待发导向先定（评论区→哪：咨询/课程/社群/Newsletter 付费版/商务合作，变现挂链等流量留住再做）
- [ ] 发布排程（B 站/抖音优先自动化；YouTube 英语主音轨+中文字幕待发布包；总开关开才自动）
- [ ] 溯源规则落地（每条自动内容关联丰羽既有材料/事件研究证据）+ 统一数据分析看板
- [ ] 文档补洞 7 篇：热点追踪 / 三平台运营 / MediaCrawler·social-auto-upload 配置 / 项目集成

## 自探索池遗留（队列空后心跳可拉）

- [ ] E5 看门狗 bat（只备脚本，不入计划任务）
- [ ] E6 photo_db 扩容词表备好（启用待丰羽定域）

## Open 分发线（跨项目，2026-09-16 董事长睡前令；滚动账本 `~/_opendist/STATE.md`）

**已全部 push 完成（2026-09-16 10:45，董事长明示 force 也可；本机需走 7897 代理，直连 GitHub 不通）**：
media `master`+`main` 双分支 force（远端旧历史已覆盖）、invest `68069e4`、flygo `8d766a8`、office `fed3ae5`、orch `f4785b8`；私仓 `FengOffice` `80531cd` 推 gitee。远端已逐一 `ls-remote` 复核。
FlyGo Release 已传：https://github.com/fengyuwang-com/Open-FlyGo/releases/tag/v2026.09.10-2037（5 个产物，尺寸已验；`assets.win.json` 为 Velopack 本地清单未传）。
- [ ] 已修（本轮自助）：**「公开仓有、私仓不跟踪」的维护盲区**——office 的 `README.md` + 13 个 `newsletter/` 文件早就发布在公开仓，但私仓从未 `git add`，于是 sync（按 `git ls-files` 决定发布集）不会重新脱敏它们、prune 也不会删它们，公开仓那一份就此冻结。已把 13 个文件在私仓提交（`80531cd`，`.env`/`uploads/` 仍被忽略），重跑 `sync --all` 后 **14 个里 13 个逐字节相同**（= 冻结的那份正是流水线产物，无需再动公开仓）。invest/flygo/media/orch 同项检查为 0（invest 1、flygo 2 均为手工门面文件，已在 `exclude-private.txt` 登记为显式决定）。
- [ ] 已修（本轮自助）：**office `docs/email-classification.md` 是一份个人收件箱快照**——红线扫描全绿、无密钥无路径，但「面试邀请 / 投递确认 / 猎头代发 / 求职状态更新」这些**行本身**就是一条「这个人在找工作」的横幅；文档还自称 `> 仓库已设为 **private**` 却躺在公开仓里（声明与事实相反，与 media 那次同源）。处置：分类逻辑与判定线索一字不动，示例值全部占位化（`<发件人>`/`<平台>`/`<机构>`/`<券商>`），规则固化进生成器（44/44 合成用例 + 真实语料归零），提交 `fed3ae5`
- [ ] **尽快拍板：历史要不要重写**——五仓已 push，office 已发布历史里的 3 个 commit（`fyoutlook1`/`~/...`/Gmail Message-ID/author 邮箱身份串）与 orch 的 `100.123.90.16` 在远端翻得到；重写=再 filter-repo + 再 force，趁没人 clone 越早代价越小
- [ ] 待拍板：方法论文档口径（media `docs/自主进化机制.md`、orch `自主进化通用方案.md`/`CEO-Playbook-v0.md`/`达成目标架构蓝图.md`/`skills/cao-ceo/`）——不含密钥路径但写透了内部运作方法。本轮只下线了「执行记录」，方法论原样保留
- [ ] 待拍板：商业计划书类含定价文档（`商业计划书.md`、`docs/飞狗计划商业计划书_v5.0.md`、`docs/飞狗商业化技术总计划.md`）是否继续公开——首发时就在公开仓，撤不撤属对外策略，本轮未擅动
- [ ] 待拍板：`open/.gitignore` 原样发布暴露内部结构提示（`.workbuddy/` 等）；第三方 skill 许可与 `skills/media-use/scripts/lib/telemetry.mjs` 上游 PostHog key
- [ ] 待拍板：`webui/data/jobs.json`（含失败堆栈）与 `content/topics.json` 是否该发布
- [ ] 待拍板（工程债）：`~/_mirror_work/` 整目录（opendist.py + 各仓 sanitize.json/exclude-private.txt + 五个复验工具）**不在任何 git 仓库里**，与「全代码铁律」相悖；建议整目录入库
- [ ] 已修（子代理落地 `_tools/opendist.py`）：身份正则放宽为带边界的 `<user>*`（漏 `<user>` 等 8 处变体）；文本白名单补 `.template`/`.svg`/`.rc`/`.env *` 族；清单八进制转义路径解码（invest 曾有 60% 条目静默漏扫）；`read_list` 跳 `#`。修后五线重扫：公开树新增真实泄露=0。「无扩展名文件被跳过」经实测是假不成立，未改
- [ ] 待拍板（换行符隐患）：全机 `core.autocrlf=true`，五个公开仓都没有 `.gitattributes`。新克隆/检出后工作区变 CRLF，再跑 `sync` 会把 CRLF 写进 open 树，造成「整文件都变了」的假 diff（`sync` 已对逐文件规则做 LF/CRLF 双形态尝试，所以不会静默漏脱敏；`git add` 会归一化回 LF，已提交内容不受影响）。根治办法：每个公开仓加 `.gitattributes`（`* text=auto eol=LF`）后 `git add --renormalize .`。**本轮未擅自添加**（会改动公开仓内容）

## 待丰羽拍板

- [ ] step6 按条归因死路径：topics.json 40 条全无 id 字段、step0 不写 id，按条归因现网永不命中——需 step0/step1 补 topic id 或改归因键（2026-09-10 审查留档）
- [ ] FENGMEM.md 超 500 行防复胖锁 → 归档拆分（留最近 50 行+索引，档案进 docs/99-档案/）
- [ ] 无人值守 v3 协议落地（GOAL.md 唯一目标 / todo 三件套验收语句 / 心跳每跳必证明 / 一晚一分支+晨报，方案见桌面《AI通宵自主运行复盘与无人值守系统设计.md》）


## 架构方向（2026-09-12 丰羽口谕：AI=唯一操作入口，web=看板+人点击+常驻LLM三类例外；79轮盘点定案四段计划，待拍板开工）

- [ ] P0 垫基（下线的前提）：①文案结构真门搬 Python（project-api.ts:210 validateScript 六规则→pipeline/lib，TS/Py 双端共用，否则拆 UI 手后 AI 路无反爬/质检）②补 AI 侧无路孤儿：leads 状态机 CLI（score/draft/drop/signals 裁决，序号+outreach 记账逻辑在 leads-store.ts 需移植）+ topic CLI（增/改/scaffold）③工作区现存 3 文件改动（no-store+导航位）先行 commit
- [ ] P1 按钮下线改只读（15 个 C 类写端点）：首页三按钮/项目详情阶段执行/harness draft·process/topics 增改 scaffold/leads-pool 干活按钮 → 全改 job 状态只读展示 + "对 AI 说"指路；例外保留不动=approve/mark-sent/receipt/release/总开关/aifeng/llm直连/PUT script（人审编辑）；策略=前端摘按钮、端点代码保一个版本周期再硬删
- [ ] P2 看板增强（让不懂的人看懂）：首页"AI 此刻在干什么"实时 job 流（源=harness jobs/队列状态）；各页指引条+人机分工图例；（可选，联 73 轮拍板）六引擎页按 76 轮定调只做状态展示不做操作入口
- [ ] P3 清尾：/api/prompt/generate 并入 build（功能重叠）；三处重复立项收敛一处（保 prompt/submit+save A2，scaffold 降级为指路）；僵尸 i18n 键清理- [x] 已办（董事长明示 filter-repo + force，2026-09-16）：**五仓历史全部重写并 force push**——blob 全量过 sanitize 规则重刷（flygo/orch 补 Tailscale IP、office 补 GuardForce/hashkey、media 补 <sync-disk>/FengVault 结构路径；commit 身份统一 `fengyuwang-com <fengyuwang-com@users.noreply.github.com>`、消息过同套脱敏）；每仓重写前后 HEAD^{tree} 逐字节一致（发布面 0 变化）；全历史红线扫描归零（剩 2 已知误报：哈希 URL 子串 `<user>`、压缩 JS 子串 `elaine`）。备份 `_mirror_work\_backup\<line>-open-prehistory.bundle`。新 tips：media master`1b6259d`/main`b3a5364`、invest `42e10ec`、flygo `b96a5ec`、office `2588f01`、orch `41bd4d7`（orch 库名 Open-FengOrchestrator）。
