@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
echo DurbunBot.exe hazirlaniyor (5-10 dakika surebilir)...
%PY% -m pip install --quiet --disable-pip-version-check -r requirements.txt pyinstaller || goto hata
%PY% -m PyInstaller --noconfirm --onefile --windowed --name DurbunBot --collect-all lightgbm --hidden-import canli_test --hidden-import telegram_kontrol --hidden-import mustafa_ml --hidden-import grafik --hidden-import matplotlib.backends.backend_agg panel.py || goto hata
copy /y dist\DurbunBot.exe . >nul
echo.
echo Hazir: DurbunBot.exe bu klasorde. Cift tiklayarak ac.
pause
exit /b 0
:hata
echo Bir hata oldu, yukaridaki yaziyi gonder.
pause
