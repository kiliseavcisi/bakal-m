@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .env (
  echo Once KURULUM.bat dosyasina cift tiklayin.
  pause
  exit /b 1
)
echo Dort model ayri pencerelerde baslatiliyor: KALITE, MUSTAFA, KUTU, MTF.
start "KALITE modeli" cmd /c BASLAT.bat
timeout /t 5 /nobreak >nul
start "MUSTAFA modeli" cmd /c BASLAT_MUSTAFA.bat
timeout /t 5 /nobreak >nul
start "KUTU modeli" cmd /c BASLAT_KUTU.bat
timeout /t 5 /nobreak >nul
start "MTF modeli" cmd /c BASLAT_MTF.bat
echo Pencereleri KAPATMAYIN. Sonuclar icin RAPOR.bat.
timeout /t 10 >nul
