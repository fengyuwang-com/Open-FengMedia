# fengmedia-ppt — FengMedia 视频专用 PPT Skill

> 2026-09-06 由 guizang-ppt-skill（AGPLv3，保留 LICENSE 与 references/scripts）fork 而来。
> 2026-09-06 v8 验收定档：**字号与图片这套标准用户验收"几乎没问题"**，新项目 deck 照本文件执行。
> 定位：**我们做的是视频，不是给人翻的 PPT**。guizang 原版是给桌面演示设计的，直接借来做视频会出现三类错配，本 skill 就是修这个的。

## 当前最佳实践（2026-09-06 用户验收版，后续继续迭代）

新 deck 的标准流程：**复制上一条片的 ppt/index.html 改内容**（字号阶梯/图片槽位/中文 chrome 都已在片子里），不要从 guizang 原模板重排。改完自查三件事：①页面上没有英文装饰 ②没有授权文字 ③图占位 ≥34vw。

### 0. 页面上每个字都必须中文且有用（废话清扫）
- 英文装饰语（FIELD NOTE / PLAYBOOK / CUT 01 / WHY / RECAP / MANIFESTO / TAKEAWAYS…）一律删或译成中文——用户原话："你英文的那个标题拿来干嘛呢？"
- 页面禁授权文字（CC BY/证书），授权落 `ppt/assets/credits.json`
- chrome 白名单：左上章节中文名、右上页码 NN / NN、署名"丰羽 ｜ 判断力值钱"、收尾 END，别的一概不出现

## 与 guizang 原版的三条差异（视频优先铁律）

### 1. 大字体系（video-type-scale）
桌面 PPT 小字 14-16px 在 1080p 视频里不可读（字号可用性红线：小屏不可读=不可用）。
视频专用字号阶梯（1920×1080 基准，vw 随缩放）：

| 角色 | 字号 | 说明 |
|------|------|------|
| 页标题 h1 | min(7.2vw, 12.5vh) | ~138px，不动 |
| lead / 页内大段 | max(54px, 3vw) | ~58px |
| 正文 / desc / 卡片说明 | max(44px, 2.6vw) | ~50px |
| meta / 标签 / 底栏 | max(36px, 2vw) | ~38px，不再有"小字"（v7.3 后再抬） |

配图槽位下限：statement 页图 ≥34vw、split 半页图占半版、人像 4/3 起步——图片是版面主角不是角标。

引用方式：模板尾部引入 `video-type-scale.css`（!important 覆盖原版全部小字号）。

### 1.5 chrome 净化（2026-09-06 用户反馈）
- 右上角只留页码（如 `03 / 07`），**不带 "SS"、不带日期**。
- 署名只写"丰羽 ｜ 判断力值钱"，**不加 "· F" 等看不懂的缩写**；收尾右角落写 END。
- 页面上任何"作者自己懂、观众看不懂"的元素一律删除（用户原话：风铃后面加个F是什么意思？）。

### 2. 页面上不出现授权文字
用户原话："人家看 PPT，他看你什么证书啊？"
- 页面/图旁**禁止出现** CC BY / Public Domain / 署名文字（figcaption 一律不写授权）。
- 授权信息落 `ppt/assets/credits.json`（每张图：文件、来源 URL、License、作者），随项目归档备查。

### 3. 图片大排版（图与字不重叠）
- 有配图的页面，图片是**版面主角不是角标**：statement 页配图占 24-30vw，split 半页图占半版。
- 人像图不许缩成 16/7 小条（很搞笑）；人像用 4/3 或竖幅大位。
- 大片空白区优先放大图，而不是留白+小字。
- 图与字**必须分栏（grid）分区**，禁止叠放。

## 与管线的接口（2026-09-09 现状）
- deck 每页 `<section class="slide" data-layout=...>`，管线 `shoot_slides.py` 分层截图
  （底图 + [data-anim] 元素透明 PNG），`make_project.py` 场景化重放入场动画。
- 渲染分流标记：文案段 `> kind: talk|aivideo` 的段，deck 对应页照常做 PPT 垫底（后期按 `kind_manifest.json` 起止换画面，字幕不动）——PPT 垫底永远有，不怕替换失败。
- 每页仍是 guizang 版式语言（瑞士风/安全橙/点阵装饰），references/ 与 scripts/（validator）照用。
- 新项目 deck 从本项目上一条片子的 index.html 复制改内容，不要从 guizang 原模板重排。
- 配图事实标准（v8《平台杀熟》验证）：Wikimedia Commons API 搜图（`gsrsearch=关键词 filetype:bitmap` 防搜出 PDF，
  `iiurlwidth=1600` 拿直链，License 过滤 PD/CC0/CC BY，UA 必须 `FengMedia/1.0 (...)` 否则 403），
  下载图 + credits.json 一起落 ppt/assets/。图片槽位：statement 页 34vw、duo/收尾页 30-34vw、
  人像/竖幅 4/3、横幅证据块 16/10~21/9。

## 上游
guizang-ppt-skill（op7418）活跃（25.7k★）；版式/组件升级可从上游抄改进，但字号体系与
本文件三条铁律永远以本 skill 为准。
