@echo off
rem Daily "Sach Ya Bhram" run: makes a new story only when fewer than daily.buffer_days of parts are queued.
rem Schedule it in Windows Task Scheduler like daily.bat, at a different time (both use ComfyUI and the GPU).

cd /d "%~dp0"
if not exist logs mkdir logs

call .venv\Scripts\activate.bat
rem Never open a browser sign-in at night: fail with a clear message in the log instead.
set MYTHSHORTS_SCHEDULED=1
echo ===== %date% %time% ===== >> logs\sach_ya_bhram.log
python run.py --channel sach_ya_bhram >> logs\sach_ya_bhram.log 2>&1
