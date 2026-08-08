# A2A Friend Scheduling Demo
This document describes a multi-agent application demonstrating how to orchestrate conversations between different agents to schedule a meeting.

This application contains four agents:
*   **Host Agent**: The primary agent that orchestrates the scheduling task. Built with ADK and delegates to the friend agents below via ADK's native `RemoteA2aAgent` (A2A protocol under the hood).
*   **Karley Agent**: An ADK agent representing Karley's calendar and preferences. Exposed over A2A via FastAPI.
*   **Nate Agent**: A CrewAI agent representing Nate's calendar and preferences. Exposed over A2A via FastAPI.
*   **Kaitlynn Agent**: A LangGraph agent representing Kaitlynn's calendar and preferences. Exposed over A2A via FastAPI.

## Setup and Deployment

### Prerequisites

Before running the application locally, ensure you have the following installed:

1. **uv:** The Python package management tool used in this project. Follow the installation guide: [https://docs.astral.sh/uv/getting-started/installation/](https://docs.astral.sh/uv/getting-started/installation/)
2. **Python 3.12+**
3. **An OpenAI API key.** Get one at [https://platform.openai.com/api-keys](https://platform.openai.com/api-keys). All four agents use it.

### Configure credentials

Each agent directory has its own `.env.example`. Copy it to `.env` and set your key in all four:
```bash
for d in karley_agent_adk nate_agent_crewai kaitlynn_agent_langgraph host_agent_adk; do
  cp "$d/.env.example" "$d/.env"
done
# then edit each .env and set OPENAI_API_KEY
```

## Run the Agents

You will need to run each agent in a separate terminal window. The first time you run these commands, `uv` will create a virtual environment (`uv sync`) and install all necessary dependencies before starting the agent.

### Terminal 1: Run Karley Agent (port 10002)
```bash
cd karley_agent_adk
uv sync
uv run --active .
```

### Terminal 2: Run Nate Agent (port 10003)
```bash
cd nate_agent_crewai
uv sync
uv run --active .
```

### Terminal 3: Run Kaitlynn Agent (port 10004)
```bash
cd kaitlynn_agent_langgraph
uv sync
uv run --active app/__main__.py
```

Each friend agent serves its A2A card at `http://localhost:<port>/.well-known/agent-card.json` and interactive API docs (via FastAPI) at `http://localhost:<port>/docs`.

### Terminal 4: Run Host Agent
The Host agent isn't served over A2A itself — it's the orchestrator you interact with directly. It talks to the three friend agents above as A2A clients (via ADK's `RemoteA2aAgent`), so **start the three friend agents first**.

```bash
cd host_agent_adk
uv sync
uv run --active adk web
```

Or from the terminal instead of the browser UI:
```bash
uv run --active adk run host
```

## Interact with the Host Agent

Once all four agents are running, open the `adk web` UI (or use `adk run host`) and try things like:
- "What friends are online?" — the Host checks which friend agents are actually reachable before treating them as available.
- "What time are they free for pickleball tomorrow?" — the Host delegates to each friend agent (Karley, Nate, Kaitlynn) via A2A, aggregates their availability, cross-checks the pickleball court's schedule, and proposes a time.
- "Book pickleball tomorrow at 6pm" — after confirming, the Host books the court and relays the confirmation.

## Host Agent architecture: why `RemoteA2aAgent` instead of a manual A2A client

Earlier versions of this demo (and the tutorial it's based on) had the Host agent talk to its friends through a hand-rolled workflow:

1. Create the Host Agent, passing in a remote URL for each friend.
2. **Prep Agent Creation:** for each URL, fetch its `AgentCard` (via `A2ACardResolver`) and save `{name, description}` into `self.agents`.
3. **Create ADK Agent:** pass that resolved `self.agents` list into the root instruction so the LLM knows who it can talk to.
4. **Send Message:** a custom `send_message` tool that took an agent name, looked up its connection, and manually built/sent an A2A `SendMessageRequest`.

That's `host_agent_adk/host/remote_agent_connection.py` plus a `send_message` tool and an `_async_init_components`/`HostAgent.create()` bootstrap in the old `agent.py` — all now removed.

This version replaces that whole pipeline with ADK's built-in `RemoteA2aAgent`, wrapped in `AgentTool` and passed as one of the Host's `tools` (**not** `sub_agents` — see below for why that distinction matters):

```python
AgentTool(
    RemoteA2aAgent(
        name="Karley_Agent",
        description="Karley's scheduling assistant...",
        agent_card="http://localhost:10002/.well-known/agent-card.json",
    )
)
```

Mapping the old steps onto what `RemoteA2aAgent`/`AgentTool` now do internally:

| Old manual step | Now handled by |
|---|---|
| 1. Pass in remote URL per friend | `agent_card=<url>` argument |
| 2. Fetch `AgentCard`, save name/description | Done internally by `RemoteA2aAgent`, but **lazily** — on first actual use, not at startup |
| 3. Feed friend list into the root instruction | `AgentTool` turns each friend into a normal function-calling tool (named/described from the wrapped agent), so it just shows up in the LLM's tool list automatically — no manual prompt-building needed |
| 4. Custom `send_message` tool (lookup connection, build request, call A2A client) | `AgentTool.run_async()` spins up a small internal `Runner` for the wrapped `RemoteA2aAgent`, which does the A2A HTTP call, and returns the friend's reply as the tool's result |

### Why `AgentTool`, not `sub_agents` — and why this matters for "ask all 3 friends and combine"

This is the part worth calling out explicitly, because it's a real functional difference, not just a style choice.

ADK sub-agents support two fundamentally different delegation modes:
- **`sub_agents=[...]` (the default / `transfer_to_agent`):** a full **conversational hand-off**. Once the Host transfers to `Karley_Agent`, control of the conversation moves to Karley's agent — it responds to the user directly, and the Host does not automatically get a turn back afterward to also ask Nate and Kaitlynn and combine all three answers. This mode is designed for routing/triage ("send this user to the right specialist"), not for fan-out-then-join.
- **`tools=[AgentTool(...)]`:** the wrapped agent behaves like a **regular function call**. Calling it runs the sub-agent to completion and returns its final text as the tool's result, in the *same* turn — exactly like calling a Python function. This is what lets the Host's LLM call `Karley_Agent(...)`, `Nate_Agent(...)`, and `Kaitlynn_Agent(...)` (in any number, in the same turn), inspect all three results, and then synthesize one combined answer for the user — the same fan-out-then-join behavior the old hand-rolled `send_message` tool had, because `send_message` was also a plain function tool, not a conversational transfer.

`RemoteA2aAgent` itself doesn't support ADK's newer `mode='single_turn'` field (that's only available on agent types that declare it, like `LlmAgent`), so for a `RemoteA2aAgent` specifically, wrapping it in `AgentTool` is the correct way to get this "callable, returns a value, combinable" behavior — using it via `sub_agents` instead would silently break multi-friend aggregation.

I verified this by calling the `Karley_Agent` tool directly: it made a real HTTP/A2A call to Karley's running server and returned its response as a plain string back to the caller — confirming the fan-out/join semantics actually work end to end, not just at the type level.

**Why make this change (vs. the old hand-rolled A2A client) at all:**
- **Far less code to maintain.** No custom client wiring, request-building, or agent-registry bookkeeping in this project — that logic now lives in, and is maintained by, the ADK/`a2a-sdk` libraries themselves.
- **No more async bootstrap hack.** The old code needed to fetch every friend's `AgentCard` *before* `root_agent` could even be constructed, which meant wrapping module-level agent creation in `asyncio.run()` (guarded by a `nest_asyncio` patch) just to shoehorn async HTTP calls into a synchronous import. `RemoteA2aAgent` resolves lazily, so `root_agent` is a plain, synchronous, top-level object again — the way ADK tooling (`adk web`, `adk run`) expects.
- **Stays current with the protocol automatically.** `a2a-sdk` 1.x was a large breaking rewrite (see the rest of this repo's history). Code that talks to the A2A client library directly has to track changes like that by hand; `RemoteA2aAgent` absorbs them internally, so this project doesn't have to be rewritten again next time the SDK changes shape.

**Trade-off:** the old code's upfront card-fetch gave a "free" one-time online/offline check, since a friend whose card couldn't be fetched was silently excluded from the prompt. Lazy resolution loses that. To keep the "which friends are online?" behavior working, this version adds a small `list_online_friends` tool (`host_agent_adk/host/agent.py`) that explicitly pings each friend's `/.well-known/agent-card.json` on demand instead of relying on a resolved-at-startup list.

## References
- https://github.com/a2aproject/a2a-python
- https://google.github.io/adk-docs/a2a/
- https://codelabs.developers.google.com/intro-a2a-purchasing-concierge#1
