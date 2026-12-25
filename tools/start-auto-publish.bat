@echo off
setlocal
cd /d "%~dp0.."

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found on PATH.
  echo Install Python 3.10 or newer, then run this again.
  pause
  exit /b 1
)

if not exist "tools\publish.json" (
  echo tools\publish.json is missing.
  echo Add the posts folder path there, then run this again.
  pause
  exit /b 1
)

echo ============================================
echo  Gitesh blog auto-publisher
echo  Watches the Obsidian vault Blog folder
echo  and pushes changes to GitHub.
echo  Close this window to stop.
echo ============================================
python tools/auto_publish.py
echo.
echo Auto-publisher exited with code %ERRORLEVEL%.
pause
