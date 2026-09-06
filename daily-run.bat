@echo off
REM FengMedia A线无人值守每日任务
REM 由 Windows 任务计划每天调用; 也可手动双击
cd /d C~/FengMedia
set DOCKER_HOST=

echo [%date% %time%] === daily-run 开始 === >> logs\daily-run.log 2>&1

REM 全自动: 爬热点 → 选题 → 脚本 → 配图 → TTS → 成片 → 登记 → 发布(B站+Newsletter)
python pipeline\run_all.py --full >> logs\daily-run.log 2>&1

REM 数据回流: B站播放/评论 → 反馈到选题库 + 更新网站视频嵌入
python pipeline\step6_feedback.py >> logs\daily-run.log 2>&1
python pipeline\step7_embed.py >> logs\daily-run.log 2>&1

echo [%date% %time%] === daily-run 结束 === >> logs\daily-run.log
