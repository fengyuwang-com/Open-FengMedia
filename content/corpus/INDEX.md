# FengMedia 全人类吸引力内容引擎 — 中文语料索引

下载日期：2026-09-11。全部来自 HuggingFace 开源数据集，经 hf-mirror.com 国内镜像下载（curl 直连 resolve URL，huggingface_hub 的 hf_hub_download 因镜像元数据校验问题不可用，已弃用该方式）。
原始文件位于 `content/corpus/raw/<数据集名>/`（该目录进 .gitignore）。

---

## 1. wangrui6/Zhihu-KOL（知乎问答，主力社媒语料）

- **HF id**: `wangrui6/Zhihu-KOL`
- **License**: 仓库未标注 license（README 无 license 字段）——仅限研究/内部使用，禁止再分发
- **内容**: 知乎问题 + 高赞回答（INSTRUCTION=问题，RESPONSE=回答，METADATA 含赞同数）
- **下载命令**:
  ```bash
  curl -sL -C - -o train-00000.parquet "https://hf-mirror.com/datasets/wangrui6/Zhihu-KOL/resolve/main/data/train-00000-of-00005-a1278ede4e8c5cdb.parquet"
  curl -sL -C - -o train-00001.parquet "https://hf-mirror.com/datasets/wangrui6/Zhihu-KOL/resolve/main/data/train-00001-of-00005-1fc2da944397e9c2.parquet"
  ```
- **分片清单**（全量共 5 分片，本次下前 2 个）:
  | 文件 | 大小 | 行数 | 字符量 |
  |---|---|---|---|
  | train-00000.parquet | 293 MiB | 201,244 | 1.526 亿 |
  | train-00001.parquet | 290 MiB | 201,244 | 1.508 亿 |
- **抽样**:
  1. Q: 怎么说服男朋友买烤箱？ A: emmmmm，首先想说的是，我买厨房用品一般是不用「说服」的……
  2. Q: 航天从业者是如何看待电视剧《你是我的荣耀》的？ A: 难得有个关于航天的剧……带着放大镜看了前18集……
  3. Q: 如何看待PayPal正式进入中国？ A: PayPal不仅是美国支付巨头……国际化程度更是让国内支付机构望尘莫及……
- **预估文本量**: ~3.03 亿字符（约 300MB 纯文本）

## 2. zirui3/zhihu_qa（知乎问答对，cc-by-4.0）

- **HF id**: `zirui3/zhihu_qa`
- **License**: CC-BY-4.0（可再分发，需署名）
- **内容**: 知乎 question/answer 对（含 answer_type、tags），jsonl.gz 单文件
- **下载命令**:
  ```bash
  curl -sL -C - -o zhihu_qa.jsonl.gz "https://hf-mirror.com/datasets/zirui3/zhihu_qa/resolve/main/zhihu_qa.jsonl.gz"
  ```
- **文件**: zhihu_qa.jsonl.gz — 115 MiB（解压后 ~350MB）
- **行数**: 224,761 条问答对，约 1.05 亿字符
- **抽样**:
  1. Q: 上海有哪些夜生活？ A: 看电视，吃夜排档，夏天可以乘凉。
  2. Q: 上海有哪些夜生活？ A: 年轻人就算了。上海的夜生活基本是钱堆起来的……
  3. Q: 上海有哪些夜生活？ A: 深夜食堂惹
- **预估文本量**: ~1.05 亿字符

## 3. FreshCrawl/rednote-xiaohongshu-notes（小红书笔记，含互动数据）

- **HF id**: `FreshCrawl/rednote-xiaohongshu-notes`
- **License**: other（README 自定义条款，仅限研究/内部使用）
- **内容**: 小红书笔记标题+正文+点赞/收藏/评论数（爆款写作风格语料，21 列含 engagement 指标）
- **下载命令**:
  ```bash
  curl -sL -C - -o rednote_notes.csv "https://hf-mirror.com/datasets/FreshCrawl/rednote-xiaohongshu-notes/resolve/main/rednote_notes.csv"
  ```
- **文件**: rednote_notes.csv — 12 MiB，10,427 条笔记，约 304 万字符
- **抽样**:
  1. 标题: 新品炫光唇釉！香奈儿真的很会做温柔色... 正文: Chanel 炫光唇釉新色84……居然带金色细闪 我晕！
  2. 标题: 今天Pick 3ce的芝芝杨梅！ 正文: 我就是 涂的过程中以及涂完 一万次想到瑞幸的杨梅 有亿点点口渴了家人们……
  3. （部分笔记为空壳仅剩 URL，用时需过滤 post_text_length>0）
- **预估文本量**: ~300 万字符（量小，但含互动数指标，适合做爆款特征分析而非批量训练）

## 4. opencsg/chinese-fineweb-edu-v2（中文精选网页语料，Apache-2.0）

- **HF id**: `opencsg/chinese-fineweb-edu-v2`
- **License**: Apache-2.0（可商用、可再分发）
- **内容**: 中文教育类高质量网页正文（text/score/source 列，score 为质量分）
- **下载命令**:
  ```bash
  curl -sL -C - -o 00000.parquet "https://hf-mirror.com/datasets/opencsg/chinese-fineweb-edu-v2/resolve/main/data/00000.parquet"
  ```
- **分片清单**（全量 631 分片共 ~600GB，只下第 0 片）:
  | 文件 | 大小 | 行数 | 字符量 |
  |---|---|---|---|
  | 00000.parquet | 928 MiB | 300,271 | 6.438 亿 |
- **抽样**:
  1. 一、公司清算所有者权益怎么分配 公司清偿所有债务后……
  2. 【曲院学子寒假行——探访社区回收工作，口罩回收须先行】……
  3. 在工地怎么申请工伤？ （1）明确劳动关系……
- **预估文本量**: ~6.44 亿字符（约 640MB 纯文本）

---

## 未采纳候选（记录原因）

- `m-a-p/MAP-CC`: license cc-by-nc-nd-4.0（禁再分发 + 禁演绎），且分片巨大（zh_books 每片 40GB），未下
- `StevenZhou0825/weibo-dataset`: 366GB tar 打包无单文件粒度，无法只取子集，未下
- `bzb2023/Zhihu-KOL-More-Than-100-Upvotes`: arrow 格式全量 1.1GB，与 Zhihu-KOL 重叠，未下
- weibo/tieba 专项语料：HF 上均为小数据集（<20MB）或情感分析标签集，无几百 MB 级社媒正文语料
