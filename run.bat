@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Crypto-agent
set PYTHONIOENCODING=utf-8

rem --- 1. Проверяем, что Python установлен ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Python не найден. Установи Python и отметь "Add to PATH".
    goto :fail
)

rem --- 2. Создаём виртуальное окружение при первом запуске ---
if not exist ".venv\Scripts\python.exe" (
    echo Создаю виртуальное окружение .venv ...
    python -m venv .venv || goto :fail
)

rem --- 3. Ставим зависимости, если это первый запуск или requirements.txt изменился ---
fc /b requirements.txt ".venv\installed_requirements.txt" >nul 2>nul
if errorlevel 1 (
    echo Устанавливаю зависимости ...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
    copy /y requirements.txt ".venv\installed_requirements.txt" >nul
)

rem --- 4. Проверяем файл настроек .env ---
if not exist ".env" (
    copy /y .env.example .env >nul
    echo.
    echo [!] Создан файл .env - впиши в него BOT_TOKEN и запусти run.bat снова.
    notepad .env
    goto :fail
)

rem --- 5. Запуск бота ---
echo.
echo Бот запущен. Остановить: Ctrl+C
echo.
".venv\Scripts\python.exe" main.py
if errorlevel 1 goto :fail
goto :eof

:fail
echo.
pause
exit /b 1
