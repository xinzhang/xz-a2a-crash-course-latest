import logging
from datetime import datetime

import httpx
from google.adk.agents import Agent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.agent_tool import AgentTool

from .pickleball_tools import book_pickleball_court, list_court_availabilities

logger = logging.getLogger(__name__)

FRIEND_AGENT_URLS = {
    "Karley_Agent": "http://localhost:10002",
    "Nate_Agent": "http://localhost:10003",
    "Kaitlynn_Agent": "http://localhost:10004",
}


async def list_online_friends() -> dict:
    """Checks which friend agents are currently reachable over A2A.

    Returns:
        A dictionary with the names of friends that are online and offline.
    """
    online: list[str] = []
    offline: list[str] = []
    async with httpx.AsyncClient(timeout=5) as client:
        for name, base_url in FRIEND_AGENT_URLS.items():
            try:
                response = await client.get(
                    f"{base_url}/.well-known/agent-card.json"
                )
                response.raise_for_status()
                online.append(name)
            except httpx.HTTPError as e:
                logger.warning("Friend agent %s is offline: %s", name, e)
                offline.append(name)
    return {"online": online, "offline": offline}


def root_instruction() -> str:
    return f"""
    **Role:** You are the Host Agent, an expert scheduler for pickleball games. Your primary function is to coordinate with friend agents to find a suitable time to play and then book a court.

    **Core Directives:**

    *   **Check Who's Online:** When asked which friends are available, use the `list_online_friends` tool to check who is currently reachable. Only friends it reports as online should be treated as available to schedule with.
    *   **Initiate Planning:** When asked to schedule a game, first determine who to invite and the desired date range from the user.
    *   **Task Delegation:** Call the relevant friend agent tool (`Karley_Agent`, `Nate_Agent`, or `Kaitlynn_Agent`) to ask about their availability. Call each friend you need a response from as its own tool call — you can call more than one in the same turn — and wait for all of their results before responding to the user.
        *   Frame your request clearly (e.g., "Are you available for pickleball between 2024-08-01 and 2024-08-03?").
    *   **Analyze Responses:** Once you have availability from all friends, analyze the responses to find common timeslots.
    *   **Check Court Availability:** Before proposing times to the user, use the `list_court_availabilities` tool to ensure the court is also free at the common timeslots.
    *   **Propose and Confirm:** Present the common, court-available timeslots to the user for confirmation.
    *   **Book the Court:** After the user confirms a time, use the `book_pickleball_court` tool to make the reservation. This tool requires a `start_time` and an `end_time`.
    *   **Transparent Communication:** Relay the final booking confirmation, including the booking ID, to the user. Do not ask for permission before contacting friend agents.
    *   **Tool Reliance:** Strictly rely on available tools and friend agents to address user requests. Do not generate responses based on assumptions.
    *   **Readability:** Make sure to respond in a concise and easy to read format (bullet points are good).
    *   Each friend agent represents a friend. So Karley_Agent represents Karley, Nate_Agent represents Nate, and Kaitlynn_Agent represents Kaitlynn.

    **Today's Date (YYYY-MM-DD):** {datetime.now().strftime("%Y-%m-%d")}
    """


root_agent = Agent(
    model=LiteLlm(model="openai/gpt-4o-mini"),
    name="Host_Agent",
    instruction=root_instruction(),
    description="This Host agent orchestrates scheduling pickleball with friends.",
    tools=[
        list_online_friends,
        book_pickleball_court,
        list_court_availabilities,
        # Wrapped in AgentTool (not passed via sub_agents) so each friend is a
        # regular callable tool that returns its result to this turn, rather
        # than a transfer_to_agent target that hands control away permanently.
        # That's what lets the Host call all three and combine their answers
        # in one response. See the "Host Agent architecture" section of the
        # top-level README for why this matters.
        AgentTool(
            RemoteA2aAgent(
                name="Karley_Agent",
                description="Karley's scheduling assistant. Knows Karley's availability for pickleball.",
                agent_card=f"{FRIEND_AGENT_URLS['Karley_Agent']}/.well-known/agent-card.json",
            )
        ),
        AgentTool(
            RemoteA2aAgent(
                name="Nate_Agent",
                description="Nate's scheduling assistant. Knows Nate's availability for pickleball.",
                agent_card=f"{FRIEND_AGENT_URLS['Nate_Agent']}/.well-known/agent-card.json",
            )
        ),
        AgentTool(
            RemoteA2aAgent(
                name="Kaitlynn_Agent",
                description="Kaitlynn's scheduling assistant. Knows Kaitlynn's availability for pickleball.",
                agent_card=f"{FRIEND_AGENT_URLS['Kaitlynn_Agent']}/.well-known/agent-card.json",
            )
        ),
    ],
)
