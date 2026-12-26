@echo off
cd /d "%~dp0"
where python3.13 >nul 2>&1
if %errorlevel% equ 0 (
    python3.13 "%~dp0cli.py" %*
) else (
    python "%~dp0cli.py" %*
)
