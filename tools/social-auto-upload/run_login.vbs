Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd.exe /k cd /d C~/social-auto-upload && .venv\Scriptsctivate.bat && python -m sau_cli bilibili login --account fengyuwang", 1, false