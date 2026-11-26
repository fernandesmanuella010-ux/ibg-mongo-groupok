@echo off
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install -r requirements.txt
set /p IBG_API_KEY=Definissez une cle API longue (ne la partagez pas) :
set IBG_API_KEY=%IBG_API_KEY%
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
