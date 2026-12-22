@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
%PY% -c "import requests, matplotlib, tzdata" >nul 2>&1 || %PY% -m pip install --quiet --disable-pip-version-check requests matplotlib tzdata
start "" %PY%w panel.py 2>nul || %PY% panel.py
