# 死神永生（AI Feng）——丰羽人格知识库聊天体

> 项目代号：**死神永生**。依据唯一章程：`FengMedia/docs/11-AI丰羽聊天体项目章程.md`（2026-09-07 立项）。
> 一句话：一个装着丰羽全部资料、按丰羽人格说话的本地 RAG 聊天体。

## 当前状态

> 2026-09-09 时效：P1 索引已接 bge-m3 本地嵌入（Chroma 单进程跑）、P2 已走用户 Token Plan 远程 API（mimo-v2.5，不占 8G 显存，密钥只在 gitignore 的 config/settings.yaml），"暂不接入/零成本全本地"已是旧描述，细则见 docs/05-里程碑与验收.md。

## 灵魂与红线

1. 人格唯一事实源：`FengMedia/assets/authorized/丰羽人格.md`。你仿的是这个魂，不是语料的平均值。
2. 只索引丰羽本人的发言与粘贴材料；AI 生成的回答一律不入索引（防人格污染）。
3. 检索是唯一事实来源，人格是唯一表达方式；冲突时事实优先、风格照旧。
4. 成本红线：索引走本地 bge-m3；生成可走用户自带 Key 的远程 API（密钥只进 gitignore 的 config/settings.yaml，不入库），不为快付费。
5. 私密材料不出库：索引前过私密过滤器，检索层再过滤一道。

## 目录结构

```
ai-feng/
├── docs/            全套设计文档（从 01 读起）
├── config/          配置（settings.example.yaml → 复制为 settings.yaml）
├── src/
│   ├── ingest/      数据接入：读 Private-AIExport 各域语料
│   ├── privacy/     私密过滤器（正则清单，落盘前剔除）
│   ├── indexing/    分块 + bge-m3 嵌入 + Chroma 持久化（stub）
│   ├── retrieval/   检索 top-k + 元数据溯源 + 出库过滤
│   ├── persona/     人格层：宪法装载、few-shot 样例、双闸门
│   ├── server/      本地 API 服务（FastAPI）
│   └── web/         Phase 1 对话页（EJS/原生 JS 风格）
├── scripts/         一次性脚本（建索引、抽 few-shot、评测）
├── data/
│   ├── raw/         过滤后的中间语料（不入 git）
│   ├── index/       Chroma 向量库（不入 git）
│   └── chat-logs/   对话日志（愿意时可回流知识库）
├── tests/           验收测试（章程 P1/P2 验收条件）
└── assets/          few-shot 说话样例等派生资产
```

## 路线图

| 阶段 | 交付 | 状态 |
|---|---|---|
| P0 架构 | 目录 + 文档 + 接口 stub | ✅ 当前 |
| P1 知识库索引 | 私密过滤 + bge-m3 索引 + Chroma | 待接模型 |
| P2 人格对话体 | Qwen 量化 + 人格 prompt + 问答页 | 待接模型 |
| P3 对外版 | 脱敏库 + 网页入口 | 未开始 |
| P4 声音（可选） | IndexTTS-2 克隆音色 | 未开始 |

## 给接手 AI 的三句话

先读 `docs/01-架构总览.md`；只索引丰羽本人的发言；检索是唯一事实来源，人格是唯一表达方式。
