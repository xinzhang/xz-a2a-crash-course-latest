#!/usr/bin/env bash
# Starts Karley, Nate, and Kaitlynn's A2A servers in the background, waits
# for them to become healthy, then launches the Host agent's `adk web` UI
# in the foreground. Ctrl+C (or closing this terminal) stops everything.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

FRIENDS=(karley_agent_adk nate_agent_crewai kaitlynn_agent_langgraph host_agent_adk)
PIDS=()

for d in "${FRIENDS[@]}"; do
  if [ ! -f "$d/.env" ]; then
    echo "Missing $d/.env. Copy $d/.env.example to $d/.env and set OPENAI_API_KEY." >&2
    exit 1
  fi
done

cleanup() {
  echo
  echo "Stopping friend agents..."
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT

echo "Syncing dependencies..."
for d in "${FRIENDS[@]}"; do
  uv sync --directory "$d" --quiet
done

echo "Starting Karley Agent on :10002..."
uv run --directory karley_agent_adk --active . > /tmp/karley_agent.log 2>&1 &
PIDS+=($!)

echo "Starting Nate Agent on :10003..."
uv run --directory nate_agent_crewai --active . > /tmp/nate_agent.log 2>&1 &
PIDS+=($!)

echo "Starting Kaitlynn Agent on :10004..."
uv run --directory kaitlynn_agent_langgraph --active app/__main__.py > /tmp/kaitlynn_agent.log 2>&1 &
PIDS+=($!)

wait_for() {
  local url="$1" name="$2"
  for _ in $(seq 1 30); do
    if curl -s -o /dev/null "$url"; then
      echo "  $name is ready."
      return 0
    fi
    sleep 1
  done
  echo "  $name did not become ready in time. Check its log." >&2
  return 1
}

echo "Waiting for friend agents to be ready..."
wait_for http://localhost:10002/.well-known/agent-card.json "Karley Agent"
wait_for http://localhost:10003/.well-known/agent-card.json "Nate Agent"
wait_for http://localhost:10004/.well-known/agent-card.json "Kaitlynn Agent"

echo
echo "All friend agents are running (logs: /tmp/{karley,nate,kaitlynn}_agent.log)."
echo "Starting Host agent (adk web)... Press Ctrl+C to stop everything."
echo

uv run --directory host_agent_adk --active adk web
