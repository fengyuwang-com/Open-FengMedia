# FengMedia Web UI — PRD

> 版本：v0.2（2026-09，单页三按钮；v0.1 三页 MVP 已归档为历史，见 git 历史）
> 状态：v0.1 作战地图已实现并在跑（webui/，Express+EJS，:23457）；本 v0.2 单页三按钮**未实现**，重做排期见 todo（W4 WebUI 3.0）。视频生产本体已不依赖本 PRD——v7 场景化是标准方案、项目制（fengmedia-video）已跑通，WebUI 只是壳。
> 动机：v0.1 长到 7 个页面，演示翻车。本版只留 1 页，傻瓜能用。

## 1. 一页结构

```
┌─────────────────────────────────┐
│  [1.写文案] [2.做视频] [3.发布]  │  ← 三个大按钮，唯一操作
├─────────────────────────────────┤
│  videos/ 成品画廊                │  ← 读傻瓜文件夹，直接播
├─────────────────────────────────┤
│  ▶ 高级（默认折叠）              │  ← 旧 7 页全塞这里：
│    作战地图/流水线/选题库/       │     pipeline/topics/calendar/
│    日历/打卡/Harness控制台       │     checkin/harness/videos
└─────────────────────────────────┘
```

| 按钮 | 干什么 | 调谁 |
|------|--------|------|
| 1.写文案 | 选一条 topics.json → 跑 step1 → 落 `scripts/` | `step1_script.py` + step8 |
| 2.做视频 | 选一篇 scripts/ → 跑 step1b→2→3b→8 → 落 `videos/` | pipeline + `step8_flatten.py` |
| 3.发布 | 选一个 videos/ → step4 登记 → step5 发 B站 → 落 `published/` | `step4/5 + fengmedia-publish` |

按钮只触发本机脚本（`child_process` 调 python），输出流式打到页面的黑框日志里，成功就刷画廊。

## 2. 数据源（只读傻瓜文件夹，不读 output/）

```
videos/     → 画廊（文件名解析 tid_标题）
published/  → 已发标记（同名文件存在即 ✅）
content/topics.json → 选题下拉（沿用）
```

`pipeline/output/{tid}/` 不再进 UI。

## 3. 非目标（沿用 v0.1）

- ❌ 不做数据库、不调付费 API、不做多用户（localhost:23457 单机）。
- ❌ Harness 发布总开关 + lineage 查看放「高级→Harness控制台」，不在首页占位（规范见 `06-编程/09-丰羽AI-Harness规范.md`）。

## 4. 技术（不变）

Express + TypeScript + EJS + FileStore，端口 23457。新增 `file-store.ts: getSillyFolders()` 扫 5 个目录。

## 5. 验收

- [ ] 首页 3 按钮 + 画廊 + 折叠高级，零解释能用。
- [ ] 点「2.做视频」跑通 t999 级别出片，`videos/` 多一个文件，画廊自动出现。
- [ ] 旧 7 个路由全部可从高级进入，无死链。
