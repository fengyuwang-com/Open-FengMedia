# 中文语料库统计（2026-09-11 下载）

- 位置：`content/corpus/raw/`（进 .gitignore）
- **总文件数：5**（含 INDEX 引用外的 README 无；纯数据 4 个数据文件）
- **总字节数：1,714,538,072 B ≈ 1.71 GB**（压缩/parquet 落盘体积）
- **总纯文本量（解压后字符数）：约 10.55 亿字符 ≈ 1.05 GB** —— 达到并远超 300MB 目标

## 按数据集分布

| 数据集 | HF id | License | 文件 | 落盘大小 | 记录数 | 纯文本量 |
|---|---|---|---|---|---|---|
| Zhihu-KOL（前 2/5 分片） | wangrui6/Zhihu-KOL | 未标注（内部用） | train-00000/00001.parquet | 580 MiB | 402,488 问答 | ~3.03 亿字符 |
| chinese-fineweb-edu-v2（第 0/631 分片） | opencsg/chinese-fineweb-edu-v2 | Apache-2.0 | 00000.parquet | 928 MiB | 300,271 篇文档 | ~6.44 亿字符 |
| zhihu_qa（全量） | zirui3/zhihu_qa | CC-BY-4.0 | zhihu_qa.jsonl.gz | 115 MiB | 224,761 问答 | ~1.05 亿字符 |
| rednote-xiaohongshu-notes（全量） | FreshCrawl/rednote-xiaohongshu-notes | other（内部用） | rednote_notes.csv | 11 MiB | 10,427 笔记 | ~304 万字符 |

## 备注

- 全部经 hf-mirror.com 镜像 curl 直连下载；huggingface_hub 走镜像报元数据校验错误，故弃用。
- 所有 parquet/csv/gz 均已用 pandas/csv/gzip 实际读验证完整可解析。
- 未下成/未采纳的候选及原因见 INDEX.md 末节。
