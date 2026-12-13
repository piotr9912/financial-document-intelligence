@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
if not exist ".venv\ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
  echo OK > ".venv\ready"
)
echo Trwa przygotowanie dokumentow i OCR.
echo Gdy pojawi sie Uvicorn running, otworz http://127.0.0.1:8004
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8004 --no-access-log
pause
exit /b
:fail
echo Sprawdz polecenie py -V i polaczenie z internetem.
pause
exit /b 1
