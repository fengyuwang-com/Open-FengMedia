@echo off
rem FengMedia scheduler setup (ASCII only, GBK-safe)
schtasks /Create /F /TN "FengMedia_step0_hotspots" /SC HOURLY /MO 2 /TR "cmd /c cd /d ~/FengMedia && python pipeline\step0_crawl.py --suggest 5 >> content\step0.log 2>&1"
schtasks /Create /F /TN "FengMedia_step6_feedback" /SC DAILY /ST 21:00 /TR "cmd /c cd /d ~/FengMedia && python pipeline\step6_feedback.py >> content\step6.log 2>&1"
schtasks /Create /F /TN "FengMedia_backup" /SC WEEKLY /ST 03:00 /TR "~/FengMedia/tools/scripts/backup_fengmedia.bat"
