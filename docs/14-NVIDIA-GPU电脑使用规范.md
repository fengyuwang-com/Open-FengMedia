# NVIDIA GPU 电脑使用规范

> 生效日期：2026-09-09
> 适用分支：`nvidia-gpu`
> 适用设备：装有 NVIDIA GPU 的这台电脑

## 核心原则

**这台电脑只做跟 NVIDIA GPU 算力有关的事情。**

## 分支规则

| 规则 | 说明 |
|------|------|
| 工作分支 | `nvidia-gpu`，日常开发全在这个分支 |
| 主线（master） | **不要随便合并**。除非是大改动且经过充分测试，才考虑提 PR 到 master |
| 小改动 | 直接在 `nvidia-gpu` 分支提交即可，不需要合回主线 |
| 仓库同步 | 每次开工前先 `git pull`，下班前 `git push`，避免本地落后太多 |

## 可以做的事

- GPU 推理脚本（TTS、图像生成、视频生成等本地模型调用）
- GPU 相关配置文件（模型路径、显存分配、CUDA 设置）
- 本地 AI 算力层的测试与调优
- GPU 性能基准测试脚本
- 与 NVIDIA GPU 相关的工具链适配

## 不要做的事

- 改与 GPU 无关的业务逻辑、内容策划、平台运营代码
- 改其他同事负责的文件（防止同一文件不同人改导致冲突）
- 改项目架构、通用框架代码（这些应该在 master 上做）
- 改 PPT 模板、字幕样式、发布脚本等非 GPU 相关内容

## 防冲突守则

这台电脑的核心风险是：**同样的文件不同人修改，合并时冲突**。

1. **只碰 GPU 相关文件**：改之前先确认这个文件是不是只有 GPU 电脑才需要改的
2. **改前看 git log**：`git log --oneline -5` 看最近谁改了什么，避免踩别人的提交
3. **小步提交**：一个功能一个 commit，不要攒一堆再提交
4. **不改公共文件**：AGENTS.md、CLAUDE.md、todo.md、plan.md 这些公共文件尽量不动，要改先和其他电脑的人对齐

## 提交规范

```
feat(gpu): 功能描述
fix(gpu): 修复描述
docs(gpu): 文档描述
test(gpu): 测试描述
```

commit message 前缀带 `gpu`，方便在 git log 里快速识别哪些是这台电脑的改动。

## 合并到 master 的条件

只有满足以下条件才能提 PR 到 master：

1. 改动经过充分测试，在 GPU 电脑上跑通
2. 不影响其他电脑的现有功能
3. 改动范围明确，只涉及 GPU 相关文件
4. 经过代码 review（哪怕只是自己过一遍）

### 合主线执行记录

- **2026-09-13 丰羽口谕「Push到主线」**：音乐家线全量（reorchestrate v1-v4 工具代码、AMT/ritornello 产线、docs 11-14、监督协议、FENGMEM/todo 台账）经 `nvidia-gpu` 合并入 master。判据满足：8+1 成品全机检达标、丰羽人耳验收「写得真好让人泪流」、纯新增不触其他电脑负责的管线代码。滚动文件（FENGMEM/todo/目录）合并时按双保留解冲突。
- 后续惯例：音乐线大版本验收（丰羽耳朵判决）后可随口谕合主线；零散修 bug 仍只留 `nvidia-gpu`。

## 日常操作清单

```bash
# 开工前
git checkout nvidia-gpu
git pull origin nvidia-gpu

# 提交
git add <gpu相关文件>
git commit -m "feat(gpu): 描述"
git push origin nvidia-gpu

# 下班前
git push origin nvidia-gpu
```
