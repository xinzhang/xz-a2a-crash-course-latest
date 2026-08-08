import logging
import os
from contextlib import asynccontextmanager

import uvicorn
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.routes.fastapi_routes import add_a2a_routes_to_fastapi
from a2a.server.tasks import InMemoryPushNotificationConfigStore, InMemoryTaskStore
from dotenv import load_dotenv
from fastapi import FastAPI
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder

from agent import root_agent
from agent_executor import create_agent_executor

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = "localhost"
PORT = 9999
RPC_URL = f"http://{HOST}:{PORT}/"


class MissingAPIKeyError(Exception):
    """Raised when no OpenAI credentials are configured."""


def build_app() -> FastAPI:
    if not os.getenv("OPENAI_API_KEY"):
        raise MissingAPIKeyError("OPENAI_API_KEY environment variable not set.")

    agent_executor = create_agent_executor()
    task_store = InMemoryTaskStore()
    push_config_store = InMemoryPushNotificationConfigStore()
    card_builder = AgentCardBuilder(agent=root_agent, rpc_url=RPC_URL)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        agent_card = await card_builder.build()
        request_handler = DefaultRequestHandler(
            agent_executor=agent_executor,
            task_store=task_store,
            push_config_store=push_config_store,
            agent_card=agent_card,
        )
        add_a2a_routes_to_fastapi(
            app,
            agent_card_routes=create_agent_card_routes(agent_card),
            jsonrpc_routes=create_jsonrpc_routes(request_handler, "/"),
        )
        yield

    return FastAPI(lifespan=lifespan)


def main():
    try:
        app = build_app()
    except MissingAPIKeyError as e:
        logger.error(f"Error: {e}")
        raise SystemExit(1)

    uvicorn.run(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()
