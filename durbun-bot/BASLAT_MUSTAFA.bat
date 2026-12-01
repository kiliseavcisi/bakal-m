@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
if not exist .env (
  echo Once KURULUM.bat dosyasina cift tiklayin.
  pause
  exit /b 1
)
set MODEL=mustafa
echo MUSTAFA modeli (cakisma + kirilim) calisiyor. Bu pencereyi KAPATMAYIN.
echo.
%PY% canli_test.py
echo.
echo Bot durdu.
pause
