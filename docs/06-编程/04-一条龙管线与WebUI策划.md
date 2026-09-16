# 一条龙管线 + WebUI 策划（2026-09-06，丰羽口谕：全部合并成一条管线，先策划不编程）

> 原则：一个项目文件夹 = 一部片子的全部家当（已有）＋ 海报 ＋ 上传包。
> 生成视频的时候顺手把文案产物、Poster、上传包全做出来；做完才问"要不要上传"。

## 一、管线合并：v9 一条龙

```
文案.md（人写/半自动）
   ↓  python pipeline/run_all.py --project <日期_主题>
① tts      配音+字幕（v8 语音链：逐句变参 + WAV 精确计时）
② cards    封面海报 + 设计背景
③ slides   deck 截图 + 分层动画
④ render   成片 final.mp4（声音三件套 + BGM）
⑤ poster   顺手生成海报（新增，见下）
⑥ review   人设评审 7 项 + QA 抽帧
⑦ package  顺手打包上传物（新增，见下）
   ↓  完成后问一句："要不要上传？" —— 用户点头才走
⑧ publish  B站/抖音（step5，总开关控制，永不自动发布）
```

### ⑤ poster 阶段（吸收 cover-gen 独门资产）
- 输出 `projects/<项目>/poster/`：`cover_16x9`(1920×1080) / `cover_9x16`(1080×1920) / `cover_1x1`(1080×1080)，png+jpg 双份
- 海报 = 单页 deck：瑞士风安全橙 poster 模板，文案自动取 `文案.md` 的标题 + 金句（`> 卡:`）
- 复用 shoot_slides 截图，换 viewport 三连拍；可选从成片抽一帧当背景（视频帧→Poster）
- 从 cover-gen 搬两项资产：按字数自动算字号算法、B站 4:3 安全区逻辑
- cover-gen 留在 tools/ 作雷军系列历史工具

### ⑦ package 阶段（上传物全在项目里）
- 输出 `projects/<项目>/upload/`：`upload_data.json`（标题/简介 280 字/tags/目标平台）+ 指定封面（poster 三选一）+ 成片引用
- 实现上吸收 step4_queue 的 `--project` 逻辑并入管线（不另起炉灶）；发布状态 `qa/publish_state.json`
- **"要不要上传"问答点**：管线跑完最后一句输出；CLI 里是问句，WebUI 里是完成卡片上的按钮。不点头就只到 package 为止

## 二、WebUI 是干什么的（定位策划）

**一句话：WebUI 是项目的驾驶舱，不是工具按钮的集合。** 现在的三按钮页是"执行器"，升级成"围绕项目夹的生命周期视图"。

三个分区（Sidebar 导航，llm-text-processor 优雅壳：暖米白+墨色+陶土橙，React19+Vite+Tailwind）：

1. **生产驾驶舱（首页）**：项目卡片墙，每张卡 = projects/ 里一个项目，显示各阶段状态徽章
   （文案→tts→渲染→海报→评审→上传包），未完成的标红灯。卡片上按钮：重跑某阶段 / 看 QA 帧 /
   打开文件夹 / "要不要上传"（完成后出现）
2. **发布台**：package 完成的项目排队区，每条显示上传包预览（封面三尺寸+标题+简介），
   "上传"按钮受发布总开关约束；发布后回填数据回流位（播放/点赞，人工录入起步）
3. **选题库**：vault 话题列表（含 53 篇成稿），点"立项"→ 自动建 `projects/<日期_主题>/`
   骨架（文案模板+来源链接），直接进驾驶舱

后端策略：现有 Express（/api/run、file-store、harness 链路）**原封不动**，加 `express.static(dist)`
托管新前端；新 API 只加三个：项目状态总览、poster/package 触发、立项。

## 三、验收标准

- 新片从文案到上传包：一条命令，零手工步骤；上传是唯一需要点头的事
- WebUI 打开能回答三个问题：**哪些片做到哪一步了 / 什么能发 / 下一部拍什么**

## 四、AI 融合机制设计（2026-09-06 深度调研结论，文件级证据见 FENGMEM N+19）

三个站给了三种成熟模式，FengMedia 要的是 **A+B 合体**：

| 模式 | 来源 | 抄什么 |
|------|------|--------|
| A：prompt 模板→AI→人审→真门 | fengweb `api.ts:538-583` | 文案生成拆成"生成草稿→人看/改→submit 后才准进 TTS"——**人必须站在 AI 和成片之间**；模板带强制 JSON 格式+"自反方"段落（"如果这个判断错了，最可能错在哪"） |
| B：ApiClient 重试+分块队列 | llm-text-processor `backend/src/apiClient.ts` | 指数退避重试 3 次、信号量并发、失败暂停不连坐、单块重试——用于多项目批量处理 |
| C：脚本执行器（现状） | FengMedia webui | 只保留"触发+看结果"，不再作为主体 |

**机制清单（对接层必做）**：
1. **JobQueue + 202/轮询**：`POST /api/run → 202 {job_id}` + `GET /api/run/:job_id`，抄 fengweb
   `job-queue.ts`——现在 /api/run 前台 await，跑一部片浏览器必超时；steps 数组逐项显示
   tts/cards/slides/render/poster/package 的 done/failed
2. **失败契约**：`fail(res, error, detail)` 三件套 + job 对象存 stderr 尾 500 字（现在只留 3 行）
3. **密钥**：env 优先 > config/harness.local.json，永不进前端；`/api/reload` 热重载换模型不重启
4. **结果全落盘零数据库**：项目夹就是真相源，网页每次现读——fengweb/FileStore 已验证这条路
5. **首页哲学**：抄 fengweb index.ejs"今天需要你判断的事排最前"——待审草稿/待发布/昨日失败驱动，
   不是画廊驱动
6. **项目详情页 = master-detail**（fengweb holding-detail 模式）：每个项目一页，能看到项目夹
   全部家当——文案（可改，改完触发重跑）、deck 预览、QA 帧、成片播放、海报三尺寸、上传包、
   每阶段的 job 历史与日志

## 五、实施顺序（待丰羽点头）

1. poster + package 两阶段并进 make_project（管线闭环，1 天）
2. WebUI 后端：JobQueue + 项目状态总览 API + 项目详情 API（1 天）
3. WebUI 前端壳：llm-text-processor 设计语言 + 驾驶舱/发布台/选题库/项目详情四页（1-2 天）
4. AI 闸门：文案草稿人审闭环（prompt-templates + submit 真门，0.5 天）
