@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================================
echo MCPOL - обновление единого репозитория
echo ============================================================

where git >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Git не найден. Установи Git for Windows.
  pause
  exit /b 1
)

git rev-parse --show-toplevel >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Каталог не является Git-клоном MCPOL.
  echo Для ZIP-установки скачай новый архив MCPOL и перенеси локальные настройки вручную.
  pause
  exit /b 1
)

echo [INFO] Текущий статус:
git status --short
echo.
echo [INFO] Получаю изменения и выполняю безопасное fast-forward обновление...
git pull --ff-only origin main
if errorlevel 1 (
  echo.
  echo [ERROR] Обновление не выполнено. Проверь локальные изменения и текущую ветку.
  echo Скрипт не сбрасывает локальные файлы и не использует force.
  pause
  exit /b 1
)

echo.
echo [OK] MCPOL обновлён.
pause
exit /b 0
