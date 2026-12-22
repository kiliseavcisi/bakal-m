@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
%PY% --version >nul 2>&1 || (
  echo.
  echo Python bulunamadi. python.org adresinden Python indirip kurun.
  echo Kurarken "Add Python to PATH" kutusunu MUTLAKA isaretleyin.
  echo.
  pause
  exit /b 1
)
echo Gerekli paket kuruluyor, bekleyin...
%PY% -m pip install --quiet --disable-pip-version-check requests tzdata lightgbm matplotlib
%PY% kurulum.py
echo.
pause
