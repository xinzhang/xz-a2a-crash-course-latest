#!/usr/bin/env bash
# Starts the greeting agent's A2A server, runs the test client against it,
# then shuts the server down. Run from anywhere; paths are resolved
# relative to this script.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

if [ ! -f .env ] && [ -z "${OPENAI_API_KEY:-}" ]; then
  echo "No .env file and no OPENAI_API_KEY set." >&2
  echo "Copy .env.example to .env and add your OpenAI API key:" >&2
  echo "  cp .env.example .env" >&2
  exit 1
fi

echo "Syncing dependencies..."
uv sync

echo "Starting agent server on http://localhost:9999 ..."
uv run --active . &
SERVER_PID=$!

cleanup() {
  echo "Stopping agent server (pid $SERVER_PID)..."
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT

echo "Waiting for server to become ready..."
for _ in $(seq 1 30); do
  if curl -s -o /dev/null http://localhost:9999/.well-known/agent-card.json; then
    break
  fi
  sleep 1
done

echo "Running test client..."
uv run --active test_client.py
