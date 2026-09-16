# FengMedia Web UI（作战地图）

本地控制台：把散落的 Markdown 状态变成能看、能点的界面。

## 技术栈

Express + EJS + TypeScript（完全复用 FengInvest `fengweb` 栈）。架构图用 vendored `mermaid.min.js` 渲染。端口 **23457**（避开 FengInvest 的 23456）。

## 页面

| 路由 | 页面 | 数据来源 |
|------|------|---------|
| `/` | 作战地图（架构图 + 工具状态 + 今日待办） | `docs/06-编程/00-系统架构图.md`、`01-工具清单.md`、`todo.md` |
| `/topics` | 选题库（增删/勾选完成，落 `content/topics.json`） | `content/topics.json` |
| `/checkin` | 每日打卡（连续天数，落 `content/checkin.json`） | `content/checkin.json` |

## 运行

```bash
# Windows
start-web.bat

# 手动
npm install
npm run dev
# → http://localhost:23457
```

## 设计原则

- **单一真理源**：架构图直接读 `00-系统架构图.md` 的 mermaid 块，改 md 图刷新即变。
- **UI 只做可视化 + 轻交互**，不碰文案/剪辑/发布（交给 MediaCrawler / social-auto-upload / 剪映）。
- **零数据库、零外部/付费 API**（守住自主可控红线）。
- 选题库 `topics.json` 与 `docs/02-主题/02-话题库.md` 是双源，靠手动同步，不自动双向。

## 已知限制

- 工具状态解析依赖 `01-工具清单.md` 表格格式（4 列）；改表格结构需同步 `src/services/file-store.ts`。
- 架构图解析取 md 里第一个 ```` ```mermaid ```` 块；将来多图需改 `getArchitectureMermaid()`。

## 回归检查（两套现成脚本，勿新建）

```bash
# 1) 静态规则通道（无需起服务）：页面存活清单 + 布局/对比度/溢出静态审计
node tools/webui-check/check.mjs            # 全量（起服务做真实渲染检查）
node tools/webui-check/check.mjs --static   # 只跑静态规则
#   可选 --css-dir / --views-dir：指向别的目录做快照自检（如 git HEAD 旧值验证）

# 2) 全功能回归（需服务在 127.0.0.1:23457 存活）
node tools/regress/regress.mjs
#   覆盖：13 页存活与关键内容标记、API 形状、4xx 守门、目录穿越、密钥外泄、
#   前端接线、XSS 审计、浏览器三宽度（390/768/1280）溢出 + WCAG 对比度探测、
#   硬编码扫描、tsc --noEmit；报告落 tools/regress/report.json
```

页面清单（两脚本同款 13 页）：`/hotspots` `/` `/draft` `/prompt` `/projects`
`/pipeline` `/publish` `/calendar` `/topics` `/videos` `/checkin` `/aifeng` `/harness`。
新增页面要同时改两个脚本里的 `PAGES` 数组。

对比度规则（加严版）：按 WCAG 2.x 计算，比值 <3:1 = error（连大字 3:1 都不过），
3~4.5:1 的正文字号 = warn；`<pre>` 无 white-space 控制或 pre-wrap 无长词断行
（overflow-wrap/word-break/overflow-x）= error；flex 行缺 min-width:0 = error。
