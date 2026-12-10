@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ============================================================
echo OLLamaLETA-MCP - установка зависимостей
echo ============================================================
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m pip install --upgrade pip
  py -3 -m pip install -r requirements.txt
) else (
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
)
if errorlevel 1 (
  echo [ERROR] Ошибка установки зависимостей.
  pause
  exit /b 1
)
echo [OK] Зависимости установлены.
pause
