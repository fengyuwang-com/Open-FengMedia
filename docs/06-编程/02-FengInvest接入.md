# FengInvest 接入

怎么把七层框架的产出变成自媒体内容。

## 内容转化路径

```
FengInvest 跑完一个标的
   → 产出 01-capability.md 到 07-report.md
   → 从中提取 2-3 个"可讲的点"
     → 有槽点的 → 暴躁模式吐槽
     → 有干货的 → 平静模式分析
     → 有反差的 → 自黑/搞笑
```

## 哪些层最容易出内容

| 层 | 出内容潜力 | 为什么 |
|----|-----------|--------|
| 02-market（市场数据） | ⭐⭐⭐⭐⭐ | 数据可视化可以直接当素材 |
| 04-quantitative（量化因子） | ⭐⭐⭐⭐⭐ | 代码跑出来的数据，很有说服力 |
| 05-qualitative（定性分析） | ⭐⭐⭐⭐ | 观点输出，适合暴躁模式 |
| 06-collision（碰撞） | ⭐⭐⭐⭐ | 正反观点打架，天然有戏剧性 |
| 03-discipline（纪律） | ⭐⭐⭐ | 自黑素材 |
| 07-report（报告） | ⭐⭐⭐ | 完整的分析可切片 |

## 快速脚本

```bash
# 跑一个分析
cd C~/FengInvest
python tools/fenginvest.py screen <TICKER>
# 看产出
ls research/companies/<TICKER>-*/<YYYY-MM-DD>/
# 找有没有"可讲的点"
# 有的话 -> 录视频
```

## 关联文档

- `docs/05-工具链/01-工具清单.md` — 工具一览
