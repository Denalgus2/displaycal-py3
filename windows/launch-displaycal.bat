@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch-displaycal.ps1" %*
exit /b %errorlevel%
