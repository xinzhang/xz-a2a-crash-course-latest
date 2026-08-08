# Simple A2A Agent Demo

This document describes a simple agent and client demonstrating the Agent to Agent (A2A) protocol using the Agent Development Kit (ADK).

The agent is a plain `google.adk.Agent` (OpenAI-backed, via ADK's LiteLLM integration) exposed over A2A via ADK's `[a2a]` extra and served with FastAPI/uvicorn. A test client shows how to discover the agent card and send it a message.

## Setup and Deployment

### Prerequisites

1. **uv:** The Python package management tool used in this project. Follow the installation guide: [https://docs.astral.sh/uv/getting-started/installation/](https://docs.astral.sh/uv/getting-started/installation/)
2. **Python 3.10+**
3. **An OpenAI API key.** Get one at [https://platform.openai.com/api-keys](https://platform.openai.com/api-keys).

## 1. Configure credentials

```bash
cp .env.example .env
# edit .env and set OPENAI_API_KEY
```

## 2. Install dependencies

This will create a virtual environment in the `.venv` directory and install the required packages.

```bash
uv sync
```

## 3. Run the Agent

Open a terminal and run the server:

```bash
uv run .
```

The agent will be running on `http://localhost:9999`. Its agent card is served at `http://localhost:9999/.well-known/agent-card.json`, and interactive API docs (courtesy of FastAPI) are at `http://localhost:9999/docs`.

## 4. Run the Test Client

Open a new terminal and run the test client:

```bash
uv run --active test_client.py
```

You will see the client fetch the agent card and interact with the agent in the terminal output.

## One-shot test script

`run.sh` starts the server, waits for it to become healthy, runs the test client against it, and shuts the server down afterward:

```bash
./run.sh
```

## References
- https://github.com/a2aproject/a2a-python
- https://google.github.io/adk-docs/a2a/quickstart-exposing/
