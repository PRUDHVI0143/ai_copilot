@echo off
cd /d "%~dp0"

:: Launch directly minimized in the Windows System Tray (Alt+D / F8 to open)
where pythonw3.13 >nul 2>&1
if %errorlevel% equ 0 (
    start "" pythonw3.13 "%~dp0app.py" --tray --restart
) else (
    where pythonw >nul 2>&1
    if %errorlevel% equ 0 (
        start "" pythonw "%~dp0app.py" --tray --restart
    ) else (
        start "" python "%~dp0app.py" --tray --restart
    )
)
exit
