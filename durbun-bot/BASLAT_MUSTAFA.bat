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
%PY% -c "import lightgbm, matplotlib" >nul 2>&1 || (echo Eksik paketler kuruluyor... & %PY% -m pip install --quiet --disable-pip-version-check lightgbm matplotlib)
echo MUSTAFA modeli (cakisma + kirilim) calisiyor. Bu pencereyi KAPATMAYIN.
echo.
%PY% canli_test.py
echo.
echo Bot durdu.
pause
