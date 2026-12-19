#!/bin/sh
# Starts the whole system: Ollama (if installed), the ML service, the API and the web app. Ctrl+C stops all.
# Ports and data can be changed with environment variables:
#   API_PORT (8000)  ML_PORT (8001)  WEB_PORT (3000)
#   ROUTER_BUNDLE    router model, default ml/models/router.joblib (not in git; ask the lead for it)
#   CHAT_DOCS        chatbot document folders separated by ':' (the chatbot answers 503 without them)
#   TESSERACT_CMD    tesseract binary if it is not on PATH (needs the `aze` language pack)
cd "$(dirname "$0")" || exit 1
API_PORT=${API_PORT:-8000}
ML_PORT=${ML_PORT:-8001}
WEB_PORT=${WEB_PORT:-3000}
ROUTER_BUNDLE=${ROUTER_BUNDLE:-$PWD/ml/models/router.joblib}
ML_PYTHON=ml/.venv/bin/python
[ -x "$ML_PYTHON" ] || ML_PYTHON=backend/.venv/bin/python

if command -v ollama >/dev/null && ! curl -s localhost:11434/api/version >/dev/null; then
  ollama serve >/dev/null 2>&1 &
fi
if [ -f "$ROUTER_BUNDLE" ]; then
  (cd ml && ROUTER_BUNDLE="$ROUTER_BUNDLE" CHAT_DOCS="$CHAT_DOCS" "../$ML_PYTHON" -m uvicorn --app-dir . service:app --port "$ML_PORT") &
else
  echo "ML service not started: $ROUTER_BUNDLE is missing. Letters will go to the review queue." >&2
fi
(cd backend && ML_URL="http://localhost:$ML_PORT" .venv/bin/python -m uvicorn app.main:app --reload --port "$API_PORT") &
(cd frontend && NEXT_PUBLIC_API_URL="http://localhost:$API_PORT" npx next dev -p "$WEB_PORT") &

echo "API: http://localhost:$API_PORT/docs   ML: http://localhost:$ML_PORT/health   App: http://localhost:$WEB_PORT   Student form: http://localhost:$WEB_PORT/send"
trap 'kill 0' INT TERM
wait
