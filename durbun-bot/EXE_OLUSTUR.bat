@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
tasklist /FI "IMAGENAME eq DurbunBot.exe" 2>nul | find /I "DurbunBot.exe" >nul && (
  echo DurbunBot.exe su anda ACIK. Once programi kapat, sonra bu dosyaya yeniden cift tikla.
  pause
  exit /b 1
)
echo DurbunBot.exe hazirlaniyor (5-10 dakika surebilir)...
%PY% -m pip install --quiet --disable-pip-version-check -r requirements.txt pyinstaller || goto hata
%PY% -m PyInstaller --noconfirm --onefile --windowed --name DurbunBot --hidden-import sade --hidden-import sade_grafik --hidden-import cuzdan --hidden-import kagit --hidden-import kume --hidden-import fib --hidden-import golge --add-data "kagit_model.npz;." --hidden-import web_yayin --hidden-import telegram_kontrol --hidden-import tzdata --collect-data tzdata --exclude-module lightgbm --exclude-module pandas --exclude-module scipy --hidden-import matplotlib.backends.backend_agg panel.py || goto hata
copy /y dist\DurbunBot.exe . >nul || goto hata
echo.
echo Hazir: DurbunBot.exe bu klasorde. Cift tiklayarak ac.
pause
exit /b 0
:hata
echo Bir hata oldu, yukaridaki yaziyi gonder.
pause
