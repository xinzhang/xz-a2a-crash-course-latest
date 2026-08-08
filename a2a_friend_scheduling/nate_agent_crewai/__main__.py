"""This file serves as the main entry point for the application.

It initializes the A2A server, defines the agent's capabilities,
and starts the server to handle incoming requests.
"""

import logging
import os

import uvicorn
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.routes.fastapi_routes import add_a2a_routes_to_fastapi
from a2a.server.tasks import InMemoryPushNotificationConfigStore, InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
)
from agent import SchedulingAgent
from agent_executor import SchedulingAgentExecutor
from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = "localhost"
PORT = 10003
RPC_URL = f"http://{HOST}:{PORT}/"


class MissingAPIKeyError(Exception):
    """Exception for missing API key."""


def build_agent_card() -> AgentCard:
    skill = AgentSkill(
        id="availability_checker",
        name="Availability Checker",
        description="Check my calendar to see when I'm available for a pickleball game.",
        tags=["schedule", "availability", "calendar"],
        examples=[
            "Are you free tomorrow?",
            "Can you play pickleball next Tuesday at 5pm?",
        ],
    )
    return AgentCard(
        name="Nate Agent",
        description="A friendly agent to help you schedule a pickleball game with Nate.",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(url=RPC_URL.rstrip("/"), protocol_binding="JSONRPC")
        ],
        default_input_modes=SchedulingAgent.SUPPORTED_CONTENT_TYPES,
        default_output_modes=SchedulingAgent.SUPPORTED_CONTENT_TYPES,
        capabilities=AgentCapabilities(streaming=False),
        skills=[skill],
    )


def build_app() -> FastAPI:
    if not os.getenv("OPENAI_API_KEY"):
        raise MissingAPIKeyError("OPENAI_API_KEY environment variable not set.")

    agent_card = build_agent_card()
    request_handler = DefaultRequestHandler(
        agent_executor=SchedulingAgentExecutor(),
        task_store=InMemoryTaskStore(),
        push_config_store=InMemoryPushNotificationConfigStore(),
        agent_card=agent_card,
    )

    app = FastAPI()
    add_a2a_routes_to_fastapi(
        app,
        agent_card_routes=create_agent_card_routes(agent_card),
        jsonrpc_routes=create_jsonrpc_routes(request_handler, "/"),
    )
    return app


def main():
    """Entry point for Nate's Scheduling Agent."""
    try:
        app = build_app()
    except MissingAPIKeyError as e:
        logger.error(f"Error: {e}")
        raise SystemExit(1)

    uvicorn.run(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()
