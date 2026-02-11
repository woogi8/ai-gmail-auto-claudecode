@echo off
chcp 65001 >nul
title Claude Code Email Agent

echo ╔══════════════════════════════════════════╗
echo ║  Claude Code Email Agent Starting...     ║
echo ╚══════════════════════════════════════════╝

cd /d "%~dp0"
python claude_email_agent.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo [오류] 에이전트가 비정상 종료되었습니다.
    echo 10초 후 재시작합니다...
    timeout /t 10 /nobreak >nul
    goto :eof
)

pause
