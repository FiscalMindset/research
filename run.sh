#!/usr/bin/env bash
# Aurora Research Engine — dev launcher (backend :8077 + frontend :3000)
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "▶ Starting backend on :8077 ..."
( cd "$ROOT/backend" && nohup uv run uvicorn app.main:app --port 8077 > /tmp/aurora_server.log 2>&1 & )

echo "▶ Starting frontend on :3000 ..."
( cd "$ROOT/frontend" && nohup npm run dev > /tmp/aurora_frontend.log 2>&1 & )

sleep 8
echo
echo "  Backend  : http://127.0.0.1:8077/api/health   (logs: /tmp/aurora_server.log)"
echo "  Frontend : http://localhost:3000              (logs: /tmp/aurora_frontend.log)"
echo
echo "Stop with: pkill -f 'uvicorn app.main' ; pkill -f 'next dev'"
