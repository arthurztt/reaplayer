@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Criando ambiente Python...
  py -3 -m venv .venv 2>NUL || python -m venv .venv
  call .venv\Scripts\activate.bat
  echo Instalando dependencias - so na primeira vez...
  python -m pip install -r requirements.txt
) else (
  call .venv\Scripts\activate.bat
)
python main.py %*
if errorlevel 1 pause
