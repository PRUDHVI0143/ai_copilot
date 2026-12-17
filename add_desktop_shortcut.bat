@echo off
set "APP_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $dir = $env:APP_DIR.TrimEnd('\'); $desktop = [Environment]::GetFolderPath('Desktop'); $shortcutPath = Join-Path $desktop 'AI Copilot.lnk'; $shell = New-Object -ComObject WScript.Shell; $s = $shell.CreateShortcut($shortcutPath); $s.TargetPath = (Join-Path $env:WINDIR 'System32\wscript.exe'); $s.Arguments = [char]34 + (Join-Path $dir 'start_silent.vbs') + [char]34; $s.WorkingDirectory = $dir; $s.IconLocation = (Join-Path $dir 'copilot.ico') + ', 0'; $s.Description = 'Start AI Copilot (Hitbullseye & Code)'; $s.Save(); Write-Host ('Desktop shortcut created: ' + $shortcutPath)"
pause
