@echo off
cd /d "%~dp0"
title Finance Intelligent Analyst - FastAPI Backend
color 0A
echo ========================================================
echo  Starting Finance Intelligent Analyst - FastAPI Backend
echo ========================================================
.\venv\Scripts\python.exe -m uvicorn v1.api.main:app --app-dir finance-rag --reload --host 127.0.0.1 --port 8000
pause
