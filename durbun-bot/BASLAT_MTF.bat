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
set MODEL=mtf
echo MTF modeli (altin botlarinin mantigi) calisiyor. Bu pencereyi KAPATMAYIN.
echo (Diger modeller ayri pencerelerde ayni anda calisabilir.)
echo.
%PY% canli_test.py
echo.
echo Bot durdu.
pause
