@echo off
chcp 65001 >nul
title KutuBot v2 - Derleme
echo ============================================
echo   KutuBot v2 : EXE ve RAR olusturuluyor
echo ============================================

where python >nul 2>&1
if errorlevel 1 ( echo HATA: Python 3.11+ kurulu degil. & pause & exit /b 1 )

if not exist .venv ( echo [1/5] Sanal ortam... & python -m venv .venv )
call .venv\Scripts\activate

echo [2/5] Bagimliliklar...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt || ( echo HATA: kurulum basarisiz & pause & exit /b 1 )

echo [3/5] Temizlik...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist release rmdir /s /q release

echo [4/5] PyInstaller...
pyinstaller KutuBot.spec --noconfirm || ( echo HATA: derleme basarisiz & pause & exit /b 1 )
copy .env.example dist\KutuBot\.env.example >nul
copy OKUBENI.txt dist\KutuBot\OKUBENI.txt >nul 2>&1

echo [5/5] Arsivleme...
mkdir release
set RAR="C:\Program Files\WinRAR\Rar.exe"
set SEVENZ="C:\Program Files\7-Zip\7z.exe"
if exist %RAR% (
  %RAR% a -r -ep1 release\KutuBot_v2.rar dist\KutuBot\*
) else if exist %SEVENZ% (
  %SEVENZ% a -tzip release\KutuBot_v2.zip .\dist\KutuBot\*
  echo NOT: WinRAR bulunamadi, ZIP olusturuldu.
) else (
  powershell -command "Compress-Archive -Path 'dist\KutuBot\*' -DestinationPath 'release\KutuBot_v2.zip' -Force"
  echo NOT: WinRAR/7-Zip yok, ZIP olusturuldu.
)

echo.
echo BITTI.  Calistirilabilir: dist\KutuBot\KutuBot.exe
echo Arsiv:  release\  klasorunu kontrol edin.
pause
