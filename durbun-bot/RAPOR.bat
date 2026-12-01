@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
echo KALITE modeli:
%PY% canli_test.py --rapor
if exist canli_islemler_mustafa.csv (
  echo.
  echo MUSTAFA modeli:
  set MODEL=mustafa
  %PY% canli_test.py --rapor
)
if exist canli_islemler_kutu.csv (
  echo.
  echo KUTU modeli:
  set MODEL=kutu
  %PY% canli_test.py --rapor
)
if exist canli_islemler_mtf.csv (
  echo.
  echo MTF modeli:
  set MODEL=mtf
  %PY% canli_test.py --rapor
)
echo.
pause
