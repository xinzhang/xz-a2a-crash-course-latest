from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

root_agent = Agent(
    model=LiteLlm(model="openai/gpt-4o-mini"),
    name="greeting_agent",
    description="A simple agent that returns a greeting",
    instruction=(
        "You are a friendly greeter. Respond with an enthusiastic greeting, "
        "in the style of a YouTube outro reminding the viewer to like and subscribe."
    ),
)
