@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >/dev/null 2>&1 || set PY=py
if not exist .env (
  echo Once KURULUM.bat dosyasina cift tiklayin.
  pause
  exit /b 1
)
set MODEL=kutu
echo KUTU modeli calisiyor. Bu pencereyi KAPATMAYIN. Durdurmak icin pencereyi kapatin.
echo (Kalite modeli icin BASLAT.bat ayri pencerede ayni anda calisabilir.)
echo.
%PY% canli_test.py
echo.
echo Bot durdu.
pause
