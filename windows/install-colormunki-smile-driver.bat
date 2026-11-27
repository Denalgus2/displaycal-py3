@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-colormunki-smile-driver.ps1" %*
exit /b %errorlevel%
