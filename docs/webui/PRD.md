# FengMedia Web UI — PRD（产品需求文档）

> 版本：v0.1（草稿，待评审）
> 日期：2026-08-23
> 状态：**MVP 已实现**（`webui/` 已跑通，三页可用）
> 目标读者：王丰羽 + 接手实现的 Claude

## 1. 背景与动机

FengMedia 系统目前「规划层 90%、执行层 0%」：人设、内容、工具、开源约束都写好了，但**全部散落在 26 篇 Markdown 里，没有任何一个地方能一眼看清系统全貌、也不能直接操作核心流程**。

最痛的两点：
1. **架构图只在 md 里**（刚建的 `docs/06-编程/00-系统架构图.md`），要翻文件才看得到，没法当「作战地图」常驻。
2. **选题库 / 打卡 / 发布流全是手填 md 表格**，没有界面就无法形成「今天该干嘛」的直观驱动。

本 UI 的目的：**把分散的 Markdown 状态变成一个能看、能点的本地控制台**。不替代任何现有工具（MediaCrawler / social-auto-upload / 剪映），只做「看得见、点得动」的那一层。

## 2. 目标（Goals）

- **G1（首要）**：首页一眼看清系统架构图（mermaid 渲染），并标注各节点当前部署状态。
- **G2**：选题库可视化——看列表、按方向筛选、标记完成、加新选题，直接驱动每天产出。
- **G3**：每日打卡——一条按钮记录「今天发了没」，自动算连续天数（streak）。
- **G4**：工具 / 部署状态板——哪些工具已部署、哪些部署中、哪些弃用，一眼可见。

## 3. 非目标（Non-goals）

- ❌ 不生成文案、不剪辑、不执行发布（那是工具链的事，UI 只做状态与入口）。
- ❌ 不做重数据分析（复盘数据为空，暂不造轮子；只预留入口）。
- ❌ 不做多用户 / 账号体系（纯本地 `localhost`，单机自用）。
- ❌ 不接付费 API（守住自主可控红线，架构图本身即是红线展示）。

## 4. 技术栈（完全复用 FengInvest fengweb）

| 项 | 选择 | 理由 |
|----|------|------|
| 后端 | **Express + TypeScript** | 与 FengInvest 一致，零学习成本 |
| 模板 | **EJS** | FengInvest 已验证 |
| 前端 | 原生 JS + 服务端渲染，**mermaid.min.js** 渲染架构图 | 直接复用 FengInvest 的 vendor 文件 |
| 数据存储 | **FileStore**：直接读写项目内 JSON / 解析 md | 不引入数据库，保持「文件即真理」 |
| 端口 | **23457**（避开 FengInvest 的 23456） | 两台可同时跑 |
| 启动 | `npm run dev`（tsc + node），或 bat/sh 脚本 | 同 FengInvest 习惯 |

> 代码目录建议：`FengMedia/webui/`（镜像 FengInvest 的 `fengweb/`），与 `docs/` 分离。

## 5. 信息架构（页面）

### MVP（第一阶段，先交付）
| 路由 | 页面 | 内容 | 数据来源 |
|------|------|------|---------|
| `/` | **作战地图**（首页） | 架构图 mermaid + 各节点状态徽标 + 今日待办摘要 | `00-系统架构图.md` + `todo.md` + `工具清单.md` |
| `/topics` | **选题库** | 4 方向分组、筛选、勾选完成、加新题 | `content/topics.json`（UI 主存） |
| `/checkin` | **每日打卡** | 今天发没发 + 连续天数 + 历史 | `content/checkin.json` |

### 第二阶段（架构跑通后）
| 路由 | 页面 | 内容 |
|------|------|------|
| `/pipeline` | **发布流水线** | queue → 录制中 → published 看板（content/queue、published） |
| `/tools` | **工具状态板** | 各开源工具部署状态、弃用记录、红线校验 |
| `/docs` | **知识库浏览器** | 浏览 docs/ 全文（参考 FengInvest 的 knowledge 视图） |

### 第三阶段（可选）
| 路由 | 页面 | 内容 |
|------|------|------|
| `/review` | **数据复盘** | 录入/展示爆款率、互动率（数据起来后） |
| `/invest` | **FengInvest 嵌入** | iframe 或跳转，内容源可视化 |

## 6. 数据模型（UI 拥有的简单文件）

```
content/
├── topics.json      ← 选题库主存（UI 读写）；结构见下
├── checkin.json     ← 打卡记录（UI 写）
├── queue/           ← 待发布（第二阶段）
├── published/       ← 已发布（第二阶段）
└── scripts/         ← 脚本草稿（第二阶段）
```

`topics.json` 结构：
```json
{
  "topics": [
    { "id": "t001", "title": "煎饼摊 ROE 比 80% A 股高", "dir": "财经吐槽", "done": false, "postedAt": null },
    { "id": "t002", "title": "AI 帮我炒股建议改算命", "dir": "程序员金融", "done": true, "postedAt": "2026-08-20" }
  ]
}
```

> 与 `docs/02-主题/02-话题库.md` 的关系：md 是「灵感草稿本」（你随手加想法）；UI 的 topics.json 是「执行清单」。提供「从 md 导入」按钮单向同步，避免两处真理。

`checkin.json` 结构：
```json
{ "records": [ { "date": "2026-08-23", "posted": true, "note": "煎饼摊视频" } ] }
```

## 7. 路由与接口（MVP）

```
GET  /                → 渲染作战地图（解析 00-系统架构图.md 的 ```mermaid``` 块 + 读 todo/工具清单状态）
GET  /topics          → 渲染选题库
GET  /api/topics      → 返回 topics.json
POST /api/topics      → 新增 / 切换 done（写回 topics.json）
GET  /checkin         → 渲染打卡页
GET  /api/checkin     → 返回 checkin.json + streak
POST /api/checkin     → 记录今日（写回 checkin.json）
```

**架构图渲染方案**：服务端读 `docs/06-编程/00-系统架构图.md`，用正则抽取 ```` ```mermaid ```` 代码块文本，注入 EJS 模板，前端 mermaid.min.js 渲染。单一真理源，改 md 图即改 UI 图。

## 8. 构建步骤（建议顺序）

1. 脚手架：`webui/` 复制 FengInvest fengweb 的 `package.json` / `tsconfig` / `mermaid.min.js`，改端口 23457。
2. `FileStore`：加 `getArchitectureMermaid()`（抽 md mermaid）、`getTopics()` / `saveTopic()`、`getCheckin()` / `saveCheckin()`。
3. 作战地图页：渲染架构图 + 顶部状态条（已部署/部署中/弃用 三色）。
4. 选题库页 + 接口。
5. 打卡页 + 接口 + streak 计算。
6. `start-web.bat` / `.sh` 启动脚本。
7. 自测：起服务，三页都能开、勾选能持久化。

## 9. 风险与备注

- **架构图状态会过时**：作战地图的状态徽标来自 `todo.md` / `工具清单.md` 文本解析，这两处若没同步更新，UI 也会显示旧状态。→ 把「改完工具状态就刷新 UI」写进习惯。
- **mermaid 块解析脆弱**：依赖 md 里唯一一个 ```` ```mermaid ```` 块；若将来加多个图需改解析逻辑。
- **双真理源（topics.json vs 话题库.md）**：靠「导入」按钮缓解，不自动双向同步。
- **不抢工具饭碗**：UI 永远只做可视化 + 轻交互，重活（爬取/发布/剪辑）交给 MediaCrawler / social-auto-upload / 剪映。

## 10. 验收标准（MVP）

- [ ] `npm run dev` 起服务，浏览器开 `http://localhost:23457` 看到架构图。
- [ ] 架构图与 `00-系统架构图.md` 一致，改 md 图刷新即变。
- [ ] 选题库能看 4 方向、勾选完成、加新题，刷新后保留。
- [ ] 打卡页点「今天发了」后显示连续天数，刷新后保留。
- [ ] 不引入任何数据库、不调任何外部/付费 API。
