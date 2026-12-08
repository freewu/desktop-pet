@echo off
rem 用 pythonw 启动，不弹出控制台窗口
setlocal
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
    echo 找不到 pythonw，请先安装 Python 3.10+ 并加入 PATH。
    pause
    exit /b 1
)
start "" pythonw "%~dp0main.py"
endlocal
