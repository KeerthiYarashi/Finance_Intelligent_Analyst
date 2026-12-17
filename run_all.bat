@echo off
cd /d "%~dp0"
title Finance Intelligent Analyst - Launcher
color 0E
echo ========================================================
echo  Launching Finance Intelligent Analyst Services
echo ========================================================
start "Finance Intelligent Analyst - Backend" cmd /k "cd /d "%~dp0" && run_backend.bat"
powershell -Command "Start-Sleep -Seconds 3"
start "Finance Intelligent Analyst - Frontend" cmd /k "cd /d "%~dp0" && run_frontend.bat"
echo ========================================================
echo  Finance Intelligent Analyst Services Launched!
echo  Backend:  http://127.0.0.1:8000/docs
echo  Frontend: http://localhost:3000
echo ========================================================
pause
