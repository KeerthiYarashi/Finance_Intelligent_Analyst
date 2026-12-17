@echo off
cd /d "%~dp0"
set CAG_MODE=auto
set LLM_PROVIDER=groq
echo Starting API CAG using GROQ_API_KEY, with existing API RAG fallback. Stop the existing backend first.
.\venv\Scripts\python.exe -m uvicorn v1.api.main:app --app-dir finance-rag --reload --host 127.0.0.1 --port 8000
pause
