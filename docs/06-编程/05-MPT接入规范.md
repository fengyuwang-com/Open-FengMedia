# MPT接入规范（MoneyPrinterTurbo）

> 决策（2026-09）：**Turbo 做渲染引擎，FengMedia 做编排+分发+思想库**。Turbo 无 B站发布、不替代 social-auto-upload。
> 上游：https://github.com/harry0703/MoneyPrinterTurbo · 选型对比见 `09-开源生态/01-开源项目研究.md`。

## 为什么是 Turbo

| 缺口 | Turbo 补什么 |
|------|-------------|
| 无真实素材（只有 Pillow 信息卡） | pexels/pixabay/coverr 免费库存 + wavespeed/seedance AI 文生视频 |
| 一次只做一条横屏 | 批量生成 + 9:16/16:9/1:1 一键切 |
| 无竖屏（抖音/小红书/视频号发不了） | 竖屏 1080×1920 原生 |
| TTS 只有晓晓 | Edge 免费打底，可切 Azure/MiniMax 等 |

## 部署

```bash
# 独立目录，不进 FengMedia 仓库（MIT 许可，仍隔离部署：只走 HTTP API，不 import 源码）
git clone https://github.com/harry0703/MoneyPrinterTurbo C~/MoneyPrinterTurbo
# 按上游 README 装依赖，config.toml 关键项：
#   LLM = DeepSeek（走 127.0.0.1:15721 代理，零新增成本）
#   video_source = pexels（先申请免费 key；烧钱档再开 wavespeed/seedance）
#   voice = edge-tts 晓晓（与 step2 一致）
```

WebUI `:8080`，API 鉴权 `x-api-key`（放本机环境变量，不进仓库）。

## 与 pipeline 的接口

```
step1 script.md ──→ Turbo API（脚本+terms）──→ 竖屏成片 ──→ step8_flatten → videos/
       ↑已有                          ↑新增分支            ↑复用
step3/3b 横屏主路线保留，Turbo 只负责竖屏/批量/真实素材三条分支。
```

- 替代关系：**互补不替代**。横屏深度版走 step3b（HyperFrames 分层）；竖屏流量版走 Turbo。
- 许可证口径：MoneyPrinterTurbo 为 **MIT**（已核对其仓库 LICENSE 文件），无传染问题；隔离部署仍保留（只调 HTTP 接口，不复制源码），与开源依赖清单（09-开源生态/02）口径一致。

## 开通顺序

1. 零成本跑通 ✅ **已验证（2026-09-04）**：本机 `C~/MoneyPrinterTurbo`（独立仓库，uv+py3.11），
   API `:8080`，task `086cf780` state=1：自带文案+本地2图+Edge晓晓+无BGM → 9:16竖屏 `final-1.mp4`（908KB，7秒）。
   关键接口：`POST /api/v1/videos`（video_script/video_materials/video_source=local/voice_name/subtitle_enabled/video_count），
   本地素材须先拷进 MPT `storage/local_videos/`（沙箱限制），`GET /api/v1/tasks/{id}` 轮询。
2. 批量：topics.json 前 10 条 → Turbo 批量任务 → `videos/` 一次 10 条。
3. 烧钱档：只给爆款翻拍开 wavespeed/seedance，平时免费素材跑量。

## 待办（全自动还差两把钥匙）

- [ ] pexels 免费 key（注册即得）→ `config.toml: pexels_api_keys`，否则只能 local/自带图。
- [ ] LLM：`127.0.0.1:15721` 代理本轮没在跑 → 先用「自带文案」（step1 的 script.md 直传 `video_script`，不经 LLM）。
- [ ] 中文字幕字体：默认 `STHeitiMedium.ttc`（macOS 字体，Windows 无）→ 首测关字幕通过；开字幕前把 `font_name` 指到 `msyh.ttc`。
