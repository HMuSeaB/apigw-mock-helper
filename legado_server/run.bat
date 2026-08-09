@echo off
chcp 65001 > nul
cd /d "%~dp0"
if not exist ".venv" (
    uv venv --python 3.12
)
call .venv\Scripts\activate.bat
uv pip install -r requirements.txt
set LEGADO_HOST=127.0.0.1
python main.py
pause
