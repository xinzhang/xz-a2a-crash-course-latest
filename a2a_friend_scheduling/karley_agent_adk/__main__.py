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
from agent import create_agent
from agent_executor import KarleyAgentExecutor
from dotenv import load_dotenv
from fastapi import FastAPI
from google.adk.artifacts import InMemoryArtifactService
from google.adk.memory.in_memory_memory_service import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = "localhost"
PORT = 10002
RPC_URL = f"http://{HOST}:{PORT}/"


class MissingAPIKeyError(Exception):
    """Raised when no OpenAI credentials are configured."""


def build_agent_card() -> AgentCard:
    skill = AgentSkill(
        id="check_schedule",
        name="Check Karley's Schedule",
        description="Checks Karley's availability for a pickleball game on a given date.",
        tags=["scheduling", "calendar"],
        examples=["Is Karley free to play pickleball tomorrow?"],
    )
    return AgentCard(
        name="Karley Agent",
        description="An agent that manages Karley's schedule for pickleball games.",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(url=RPC_URL.rstrip("/"), protocol_binding="JSONRPC")
        ],
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        capabilities=AgentCapabilities(streaming=True),
        skills=[skill],
    )


def build_app() -> FastAPI:
    if not os.getenv("OPENAI_API_KEY"):
        raise MissingAPIKeyError("OPENAI_API_KEY environment variable not set.")

    adk_agent = create_agent()
    runner = Runner(
        app_name="Karley Agent",
        agent=adk_agent,
        artifact_service=InMemoryArtifactService(),
        session_service=InMemorySessionService(),
        memory_service=InMemoryMemoryService(),
    )
    agent_executor = KarleyAgentExecutor(runner)
    agent_card = build_agent_card()

    request_handler = DefaultRequestHandler(
        agent_executor=agent_executor,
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
    try:
        app = build_app()
    except MissingAPIKeyError as e:
        logger.error(f"Error: {e}")
        raise SystemExit(1)

    uvicorn.run(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()
