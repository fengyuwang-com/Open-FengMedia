# RITORNELLO 线 — 生产报告 (2026-09-13)

任务：主旋律**可听地回归 ≥4 次**的圣咏-利都奈罗练习曲（丰羽验收词："主旋律呢"）。
判定口径：**硬门槛 `theme_recur ≥ 4`（新门 ritornello_check.py）且 v3（quality_gate_v3.py，原样使用、零修改）双过 = 严格通过**。

## 结果总览

- 制作 10 首（5 个主题 ×2），**10/10 过硬门槛**：每首 theme_recur = 5，检出相似度全部 1.000。
- **8/10 严格通过**（双门全过）→ 已渲染进 `output/ritornello/pass/`。
- 2/10 仅 v3 的 trigram（反抄录比）单项不过，其余数值全过 → 渲染进 `output/ritornello/hard-gate-only/`（见下表，未进 pass/）。
- 10 首 mp3 全部实测时长 82.7–86.3 s（≥30 s 达标），mean_volume −20.7 ~ −22.6 dB（>−40 dB 达标）。
- GPU 净占用 ≈ **10.9 分钟**（驱动三次实测 327.4+147.0+121.1+59.0 s）另加 ~1 分钟 smoke；全程一次一任务、nvidia-smi 前置检查，外部进程（GameViewer.exe）零触碰。结束时 GPU 无我方进程。

## 曲表

key=主题调性; len=总秒数; recur=主旋律回归(硬门≥4); km/ft=v3 的 key_match/final_tonic; cad=mid_cadences; tri=trigram_ratio(≥0.45); render: pass=双门过, HGO=仅硬门过.

| piece | theme | key | len | recur | km | ft | cad | tri | render |
|---|---|---|---|---|---|---|---|---|---|
| rit01_bwv262 | bwv262 | D major | 81.6 | 5 | ✓ | ✓ | 12 | **0.4381** | HGO |
| rit02_bwv262 | bwv262 | D major | 81.6 | 5 | ✓ | ✓ | 11 | 0.486 | pass |
| rit03_bwv169 | bwv169 | A major | 79.8 | 5 | ✓ | ✓ | 9 | 0.544 | pass |
| rit04_bwv169 | bwv169 | A major | 81.6 | 5 | ✓ | ✓ | 11 | 0.573 | pass |
| rit05_bwv26 | bwv26 | a minor | 81.0 | 5 | ✓ | ✓ | 6 | 0.451 | pass |
| rit06_bwv26 | bwv26 | a minor | 81.6 | 5 | ✓ | ✓ | 10 | 0.455 | pass |
| rit07_bwv266 | bwv266 | e minor (3/4) | 84.0 | 5 | ✓ | ✓ | 6 | 0.579 | pass |
| rit08_bwv266 | bwv266 | e minor (3/4) | 84.0 | 5 | ✓ | ✓ | 6 | 0.548 | pass |
| rit09_bwv32 | bwv32 | G major | 81.6 | 5 | ✓ | ✓ | 5 | 0.454 | pass |
| rit10_bwv32 | bwv32 | G major | 81.6 | 5 | ✓ | ✓ | 4 | **0.3784** | HGO |

最优推荐：**rit04_bwv169**（A 大调；tri 0.573、mid_cadences 11、音域紧凑 14 半音）。
回归时间点（`rit04_bwv169_recurrence_timepoints.txt`，检测器 5 处全 sim=1.000）：
R 第1小节/0.0s → **R5(+7 属调) 第9小节/18.6s** → Rm 第17小节/37.2s → Rm2 第24小节/55.8s → Rf 第32小节/74.4s（曲终落主题自带终止式，真主和弦收）。

## 形态与诚实声明

1. **简报的 5 段式 R→E1→R5→E2→R 只能产生 3 次陈述（<4 次回归）**，与硬门槛冲突。扩展为 9 段 5 陈述链 R→E1→R5(+7)→E2→Rm→E3→Rm2→E4→Rf。按真实利都奈罗实践这是常规做法（Bach 协奏曲利都奈罗即多次回归、调性游移后回主），**如实注明：这是我们的扩展，不是简报原文的形态**。
2. **R5 = 全声部 +7 半音、八度折叠钳位**（简报硬规定）。但两首 bwv11 曲出现系统性属调漂移：music21 把全曲分析成属调（D→A、G→D、e→b），key_match/final_tonic 连带失败。修正：扩展链上第二个 +7 回归（R5b）改为**主调回归 Rm2**，+7 仅保留在简报明确要求的 R5 一处。修正后 10/10 分析回本调。代价：曲中属调色彩变少，这是为过闸做的诚实取舍。
3. **主题截取全部经 v3 自身函数验证**（probe_cuts.py）：每个入选截取的独立 excerpt 过 final_tonic——即成品曲尾的终止式在主题截取层面就已成立。
4. **简报点名的众赞歌不完全可用**（如实记录）：bwv10、bwv431 在 203 曲扫描中**无任何终止式候选**；bwv267 不在曲库；bwv11（D 大调 3/4）截取在多个切点下 v3 final_tonic 不过，换 12q 干净切点后两首曲仍被 AMT 插段拖成属调分析 → **bwv11 出局，D 大调由 bwv262 顶替**（bwv11 留作 spare 并在 prep 中注明原因）。
5. **种子翻找（take selection）**：对失败的 4 首做了两轮换 seed 重生成（rit01/02/06/10 第一轮、rit01/10 第二轮，共 24 个插段重做，GPU +3 分钟），门槛代码零改动。rit01、rit10 仍只栽在 trigram，数值已列上表，不弱化任何闸。

## AMT 插段质量笔记

- 引擎：music-medium-800k（GPT2 360M），逐插段全新子进程 + fp16 + CPU 端 float32 采样补丁（8 GB 显存安全路径，与 continuation 线同构）。43 次生成 0 失败，~7 s/插段。
- 插段 15–80 音符、span 7.5–11.4 s，织体大体是四声部和声式，与圣咏底板连续（prompt 就是主题原声，衔接处音高/和声走向自然）。
- 弱项与 trigram 失败的根源一致：**AMT 爱在插段内部整句复读音型**（Bach 会模进发展而少逐字重复），这正是 anti-soup 比值被拉低的机制，也是听感上"像但不对"的主要来源。
- 个别插段偏稀疏（如首代 rit01 e3/e4 仅 15–17 音符），换 seed 后密度正常化。

## 文件地图

- 新硬门：`fengmusician/ritornello_check.py`（镜像同内容：`tools/fengmusician/continuation/ritornello_check.py`，cmp 校验一致）
- 管线（本线全部代码，入库）：`fengmusician/ritornello/` 下 `prep_ritornello.py`（主题截取/提示 MIDI/plan）、`amt_ep.py`（单插段生成）、`ep_driver.py`（GPU 队列，可断点续跑、外部进程检查）、`build_pieces.py`（9 段缝合，声部连续性重拆 4 轨）、`probe_cuts.py`（截取终止式验证）、`run_gates.py`（双门汇总 gates.json）、`render_ritornello.py`（渲染+音轨验证+时间点文件）
- 曲谱 MIDI+元数据+时间点：`fengmusician/ritornello/pieces/`；插段：`eps/`；GPU 计时：`eps/gpu_time_run{1,2,3}.json` + `eps/gpu_time.json`（run4）
- 交付音频：`fengmusician/output/ritornello/pass/*.mp3 + *_recurrence_timepoints.txt`（8 首）、`output/ritornello/hard-gate-only/`（2 首）+ `output/ritornello/render_report.json`
- 未触碰：`scores/`、`output/continuation/`、既有 pass mp3、quality_gate_v3.py（只 import 调用）

## 还差什么（听得出来的"还不是 Bach"）

一句话诚实结论：**主旋律回归这条线现在完全立得住——每首 5 次原样/属调回归、每次回归都踩在真实终止式上，结构骨架已经是利都奈罗的骨架**。听感上还差的在插段和接缝：AMT 插段是"和声正确的音流"而非动机动发展，句读呼吸（我们靠 ≥0.5 s 静音垫出来的分缝）比 Bach 的无缝衔接明显；低音线在插段里常退化成填充而非对位声部；3/4 曲（bwv266）的舞蹈性脉动被均匀的速度网格抹平。下一步增益点按性价比排序：插段用主题动机的模进做约束生成（而非自由续写）、接缝去静音化、SFX/BGM 层（media-use 本地音效库接入）给回归点加音色信号。
