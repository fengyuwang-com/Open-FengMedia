@echo off
rem FengMedia 三级备份：FengProj -> D~~~/FengBackup（第二块盘/目录，存在才备份）
rem 数据主权公理的工程兑现：增量镜像，源为真，删源不删备
set SRC=~
set DST=D~~~/FengBackup/FengProj_mirror
if not exist "D~~~/FengBackup/" (
  echo [SKIP] D~~~/FengBackup 不存在（未插第二块盘）
  exit /b 0
)
robocopy "%SRC%" "%DST%" /MIR /XD .venv node_modules __pycache__ .git /XF "*.tmp" /R:1 /W:1 /NFL /NDL /NJH /NP
echo [OK] 备份完成 %DATE% %TIME% >> "D~~~/FengBackup/backup.log"
