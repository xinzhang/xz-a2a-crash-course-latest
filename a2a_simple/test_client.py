import asyncio
import uuid

import httpx
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.types import AgentCard, Message, Part, Role, SendMessageRequest

BASE_URL = "http://localhost:9999"


async def main() -> None:
    async with httpx.AsyncClient() as httpx_client:
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=BASE_URL)

        try:
            print(f"Fetching public agent card from: {BASE_URL}")
            agent_card: AgentCard = await resolver.get_agent_card()
            print("Fetched public agent card")
            print(agent_card)
        except Exception as e:
            print(f"Error fetching public agent card: {e}")
            raise RuntimeError("Failed to fetch public agent card") from e

        factory = ClientFactory(
            ClientConfig(httpx_client=httpx_client, streaming=False)
        )
        client = factory.create(agent_card)
        print("A2A client initialized")

        message = Message(
            message_id=str(uuid.uuid4()),
            role=Role.Value("ROLE_USER"),
            parts=[Part(text="Hello, how are you?")],
        )
        request = SendMessageRequest(message=message)

        print("Sending message")
        async for response in client.send_message(request):
            print("Response:")
            print(response)


if __name__ == "__main__":
    asyncio.run(main())
