@echo off
cd /d "%~dp0"

:: Launch silently in background using Python 3.13 (where dependencies are installed)
where pythonw3.13 >nul 2>&1
if %errorlevel% equ 0 (
    start "" pythonw3.13 "%~dp0app.py" --restart
) else (
    where pythonw >nul 2>&1
    if %errorlevel% equ 0 (
        start "" pythonw "%~dp0app.py" --restart
    ) else (
        start "" python "%~dp0app.py" --restart
    )
)
exit
