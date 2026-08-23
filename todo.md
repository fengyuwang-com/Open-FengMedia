# FengMedia 任务台账

## 待办（队列）

### 文档补洞（2026-08-23 盘点：索引承诺 26 篇，实际仅 19 篇）
- [ ] 写 docs/02-主题/03-热点追踪.md（MediaCrawler 数据落点文档，部署完成后立即接上）
- [ ] 写 docs/04-平台/02-小红书运营.md、03-B站运营.md、04-抖音运营.md（三篇全缺）
- [ ] 写 docs/05-工具链/02-MediaCrawler配置.md（等部署跑通后按实况写）
- [ ] 写 docs/05-工具链/03-social-auto-upload配置.md（已部署但无配置文档）
- [ ] 写 docs/05-工具链/04-项目集成.md（FengProj 各项目联动方式）
- [ ] 建 content/queue、content/published、content/scripts 目录结构（CLAUDE.md 项目地图承诺，现只有 checkin.md）

### 部署与接入
- [ ] 部署 MediaCrawler 接入选题流（子代理后台进行中；替代 SeekMoney-ai）
- [ ] 集成 Wechatsync 图文多平台同步（补齐 social-auto-upload 的视频发布）
- [ ] 部署 Dify 私有 AI 中台（LLM 后端指向本地 vLLM/Ollama）
- [ ] 测试 GPT-SoVITS 克隆暴躁音色做配音
- [ ] 测试 AutoX + jianying-editor-skill 视频混剪/去重流水线
- [ ] 建立统一数据分析仪表板（整合各项目复盘数据）
- [ ] 评估 MoneyPrinterTurbo / MoneyPrinterPlus 做短视频生成+国内自动发布（LLM 端点须可指向本地）
- [ ] 处置 C~/SeekMoney-ai 残留目录（已弃用，数据层全走付费 API；可删或留作参考）

## 已完成

- [x] 派 4 个子代理并行检索开源项目（内容创作/AI生成/数据分析/多平台发布）
- [x] 汇总 60+ 个相关开源项目，写入 docs/09-开源生态/01-开源项目研究.md
- [x] 更新 docs/00-目录.md 索引
- [x] 建立本项目 todo.md 台账
- [x] 写《开源依赖清单》(02)：区分已依赖 / 可依赖 / 已规划未落地，含许可证与系统环节映射
- [x] SeekMoney-ai 部署中止并弃用：源码核实 8 个数据源全部路由付费第三方 API（TikHub 等），违背「开源自主可控」硬约束
- [x] 核验 20 个关键开源项目真实性，输出 docs/09-开源生态/核验记录.md（3 处 URL 已修正）
- [x] 全量文档同步：研究文档标注自主可控约束与 SeekMoney-ai 弃用、依赖清单刷新状态、工具清单更新部署实况、记忆库固化约束
- [x] 2026-08-23 项目缺口盘点：索引承诺 26 篇文档实际 19 篇，7 篇缺文档已列入待办；content 三件套目录缺失已列入待办
- [x] 评估 Beav 小红书 AI 工作台 → 已列入 02-开源依赖清单 P1（AI 可指本地 Ollama，符合约束）
- [x] 建系统架构图 docs/06-编程/00-系统架构图.md（mermaid 端到端总览，标注自主可控红线）
- [x] 建 FengMedia 本地作战地图 Web UI（webui/，Express+EJS，端口 23457）：作战地图（架构图渲染+工具状态+待办）、选题库、每日打卡三页已跑通
