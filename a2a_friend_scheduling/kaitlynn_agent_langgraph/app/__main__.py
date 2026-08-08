import logging
import os
import sys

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
from app.agent import KaitlynAgent
from app.agent_executor import KaitlynAgentExecutor
from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = "localhost"
PORT = 10004
RPC_URL = f"http://{HOST}:{PORT}/"


class MissingAPIKeyError(Exception):
    """Exception for missing API key."""


def build_agent_card() -> AgentCard:
    skill = AgentSkill(
        id="schedule_pickleball",
        name="Pickleball Scheduling Tool",
        description="Helps with finding Kaitlyn's availability for pickleball",
        tags=["scheduling", "pickleball"],
        examples=["Are you free to play pickleball on Saturday?"],
    )
    return AgentCard(
        name="Kaitlynn Agent",
        description="Helps with scheduling pickleball games",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(url=RPC_URL.rstrip("/"), protocol_binding="JSONRPC")
        ],
        default_input_modes=KaitlynAgent.SUPPORTED_CONTENT_TYPES,
        default_output_modes=KaitlynAgent.SUPPORTED_CONTENT_TYPES,
        capabilities=AgentCapabilities(streaming=True),
        skills=[skill],
    )


def build_app() -> FastAPI:
    if not os.getenv("OPENAI_API_KEY"):
        raise MissingAPIKeyError("OPENAI_API_KEY environment variable not set.")

    agent_card = build_agent_card()
    request_handler = DefaultRequestHandler(
        agent_executor=KaitlynAgentExecutor(),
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
    """Starts Kaitlyn's Agent server."""
    try:
        app = build_app()
    except MissingAPIKeyError as e:
        logger.error(f"Error: {e}")
        sys.exit(1)

    uvicorn.run(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()
