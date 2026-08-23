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
