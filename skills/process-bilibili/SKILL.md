# `/process-bilibili` — B站内容处理全管线

B站视频 → 音频下载 → Groq 转写 → 规则预处理 → DeepSeek 校正（强制标点分段）→ 输出同步 → 合并 → 清单更新。

> **核心原则：** 任何新转录的文本在校正阶段**必须**添加中文标点符号和段落分段。这是不可选择的硬规则（见下方 #5 校正规则）。

---

## 工作目录

```
C~/Qiheng/
├── audio/                    ← 音频 MP3
├── bilibili_transcripts/     ← 转写原文 + 校正稿
├── output_bilibili/          ← 最终输出（专辑分类）
│   ├── 合集·奇衡涨知识2024/
│   ├── 合集·奇衡DK-林奇拾贝/
│   └── ...
├── output_merged/            ← 全量合并 + 分割块
├── tools/                    ← Python 脚本
├── config/                   ← 配置
├── state/                    ← 运行状态
├── pipeline_config.json      ← 全局配置
└── project_manifest.json     ← 文件清单
```

---

## 管线流程（8 阶段）

### 0. 环境检查

确认依赖：
- Python 3.10+
- `tools/config_helper.py` 可加载 `pipeline_config.json`
- API 可达（DeepSeek V4 Flash @ OpenCode Go）
- `state/` 目录存在

### 1. 音频下载

```
python tools/download_bilibili_audio.py
```

基于 BV 列表（`config/bilibili_bvs_*.txt`）逐个下载 MP3。已下载跳过。3 并发防限流。

**输出：** `audio/BVxxx.mp3`

### 2. Groq 转写

```
python tools/batch_transcribe.py --batch-size 50
```

Groq whisper-large-v3-turbo，逐个处理 `audio/*.mp3` → `bilibili_transcripts/BVxxx_标题.txt`。

**注意：** Whisper 原始输出为脏数据（无标点、无分段、含同音错字、可能单字重复）。后两步专门处理。

**输出：** `bilibili_transcripts/BVxxx_标题.txt`

### 3. 规则预处理

```
python tools/fix_transcripts.py
```

静态替换表（最长匹配优先），零成本修复已知错误：
- "齐横" → "奇衡"
- "贴线" → "贴现"
- "涅夫三十年" → "聂夫三十年"
- ... 200+ 条规则

**输出：** 原地修改 `bilibili_transcripts/` 下的原始文件。

### 4. DeepSeek 校正（核心）

```
python tools/llm_correct_transcripts.py --batch-size 100
```

**模型：** `deepseek-v4-flash` @ OpenCode Go
**配置：** `pipeline_config.json` → `llm.api_url`, `llm.model`

#### 校正规则（不可修改）

SYSTEM_PROMPT 固定为：

```markdown
你只做一件事：把一段语音识别文案修正为通顺的中文，然后**只输出修正后的文案本身**。不要解释，不要思考过程，不要添加任何注释。

规则：
1. **严禁添加任何注释、说明、括号注（如"应为XXX"）。只输出文本。**
2. 修正语音识别错误：同音错字、断句错误、标点错误
3. **必须添加中文标点符号（， 。！？等），并按语义分段落，段落之间空一行。**
4. 修正后文案要通顺连贯，符合正常中文阅读习惯
5. 保留所有内容，不删减、不改写、不润色
6. 直接输出修正结果，不要加任何多余文字
7. 即使原文看起来已经通顺，也必须加标点分段后输出。永远不要输出空内容。
```

**关键参数：**
- `temperature: 0.1`（低随机性，稳定输出）
- `thinking: {"type": "disabled"}`（禁用 DeepSeek 推理模式，否则 content 字段为空）
- `max_tokens: len(text) + 3000`（确保完整输出）
- 超长文本自动分块（按句子边界，每块 ≤4000 字符）
- `requests.Session()` + Retry 适配器（SSL 容错，600s 超时）

**状态跟踪：** `state/correct_state.json` 记录已处理文件的绝对路径，跳过重复。

### 5. 质量校验

校验位点（每个校正批次后执行）：

| 检查项 | 方法 |
|--------|------|
| 标点密度 | 每千字至少 50 个标点 |
| 段落数 | 全文应含多个段落（空行分隔） |
| 中文字符比例 | ≥80%（排除空白/噪音文件） |
| 重复字残留 | "者者者" 模式检测 |
| 内容截断 | 校正版不应比原文短 70%+（长文本） |

**人工抽检：** 每个专辑层抽样 1-2 个，对比 raw vs corrected。

### 6. 输出同步

校正版文件（`*_corrected.txt`）同步到 `output_bilibili/`：

```
bilibili_transcripts/BVxxx_标题_corrected.txt
  → 有专辑映射: output_bilibili/合集·xxx/BVxxx_标题_corrected.md
  → 无专辑映射: output_bilibili/BVxxx_标题_corrected.md
```

工具：`tools/organize_transcripts.py`（按 `config/_series_mapping.json` 组织专辑结构）

### 7. 合并 & 分割

```
python tools/merge_and_generate.py
```

- 合并全部 `_corrected.md` 为 `output_merged/Qiheng_All_Transcripts.md`
- 按 ~500KB 在章节边界分割为 `Qiheng_part001~014.md`
- 更新 `summary.md`

### 8. 更新清单

```python
# project_manifest.json 更新
# 标记每个文件的完整生命周期状态
```

自动运行在合并步骤之后。

---

## 快速启动

| 场景 | 命令 |
|------|------|
| **全量跑** | `/process-bilibili full` |
| **仅校正已有转录** | `/process-bilibili correct` |
| **校正 → 输出 → 合并** | `/process-bilibili finish` |
| **仅合并输出** | `/process-bilibili merge` |
| **查看进度** | `/process-bilibili status` |

---

## 历史教训

### 先定规则，再跑流程（2026-07）

79% 的文件因未在 SYSTEM_PROMPT 中强制标点分段而返工。DeepSeek 输出了没标点的原文，脚本以为「校正通过」就过了。此后新增规则 #3（强制标点）和 #7（即使通顺也加标点），并在校验环节加入标点密度检查。

### DeepSeek 推理模式导致空输出

`thinking: {"type": "disabled"}` 必须显式设置。否则 `choices[0].message.content` 为空，回退到原文。

### SSL 超时（长文本）

长文本（~10K 字符）在 300s 超时。使用 `requests.Session()` + Retry 适配器 + 600s 超时解决。

---

## 故障处理

| 症状 | 原因 | 处理 |
|------|------|------|
| 校正后文件没变 | 推理模式未禁用 | 检查 `thinking: {"type": "disabled"}` |
| 校正后无标点 | SYSTEM_PROMPT 版本旧 | 确认使用含规则 #3 的版本 |
| 校正到一半卡住 | SSL/网络中断 | 重跑，state 会跳过已完成的 |
| 转写文件为空 | Whisper 错误 | 查看 `logs/`，重新转写该 BV |
| 输出目录缺失 | 未运行 organize | 先跑同步步骤 |
