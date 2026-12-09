@echo off
rem Daily MythShorts run. Schedule this in Windows Task Scheduler (see SETUP.md, Step 9).
rem ComfyUI is started automatically by the image step (comfyui.dir in config.yaml).

cd /d "%~dp0"
if not exist logs mkdir logs

call .venv\Scripts\activate.bat
rem Never open a browser sign-in at night: fail with a clear message in the log instead.
set MYTHSHORTS_SCHEDULED=1
echo ===== %date% %time% ===== >> logs\run.log
python run.py >> logs\run.log 2>&1
