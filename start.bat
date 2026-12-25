@echo off
setlocal
cd /d "%~dp0"
title Demo order bot

if exist ".venv\Scripts\python.exe" goto deps
echo Creating Python environment...
py -3 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto nopython

:deps
echo Checking packages...
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto pipfail

if not exist ".env" copy ".env.example" ".env" >nul
findstr /r "^BOT_TOKEN=." ".env" >nul || goto edit
findstr /r "^ADMIN_ID=[0-9]" ".env" >nul || goto edit
goto run

:edit
echo Fill in BOT_TOKEN and ADMIN_ID, save the file and close Notepad.
start /wait notepad ".env"

:run
echo Starting the bot. Press Ctrl+C to stop it.
".venv\Scripts\python.exe" bot.py
goto end

:nopython
echo Python was not found. Install Python 3.11 or newer from python.org
goto end

:pipfail
echo Could not install the packages. See the message above.

:end
pause
