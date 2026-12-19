#!/bin/sh
# Mac/Linux version of dev.ps1: starts Ollama (if installed), the API on 8000 and the web app on 3000.
# Ctrl+C stops all of them.
cd "$(dirname "$0")" || exit 1

if command -v ollama >/dev/null && ! curl -s localhost:11434/api/version >/dev/null; then
  ollama serve >/dev/null 2>&1 &
fi
(cd backend && .venv/bin/python -m uvicorn app.main:app --reload --port 8000) &
(cd frontend && npm run dev) &

echo "API: http://localhost:8000/docs   App: http://localhost:3000   Student form: http://localhost:3000/send"
trap 'kill 0' INT TERM
wait
