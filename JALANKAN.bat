@echo off
setlocal
cd /d "%~dp0"
title RuteKita - Optimasi Rute Sampah

set "PYTHON="
where py >nul 2>nul
if not errorlevel 1 set "PYTHON=py -3"
if not defined PYTHON (
  where python >nul 2>nul
  if not errorlevel 1 set "PYTHON=python"
)
if not defined PYTHON (
  echo Python tidak ditemukan. Install Python dan centang Add Python to PATH.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Membuat virtual environment...
  %PYTHON% -m venv .venv
  if errorlevel 1 (echo Gagal membuat virtual environment.& pause & exit /b 1)
)

echo Memasang library yang dibutuhkan...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (echo Instalasi library gagal. Periksa koneksi internet.& pause & exit /b 1)

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:5000"
echo RuteKita berjalan di http://127.0.0.1:5000
".venv\Scripts\python.exe" app.py
pause
