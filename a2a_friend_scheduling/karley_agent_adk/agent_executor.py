import logging
from collections.abc import AsyncGenerator

from a2a.server.agent_execution import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import Task, TaskState, TaskStatus
from a2a.utils.errors import UnsupportedOperationError
from google.adk import Runner
from google.adk.a2a.converters.part_converter import (
    convert_a2a_part_to_genai_part,
    convert_genai_part_to_a2a_part,
)
from google.adk.events import Event
from google.genai import types

logger = logging.getLogger(__name__)


class KarleyAgentExecutor(AgentExecutor):
    """An AgentExecutor that runs Karley's ADK-based Agent."""

    def __init__(self, runner: Runner):
        self.runner = runner

    def _run_agent(
        self, session_id, new_message: types.Content
    ) -> AsyncGenerator[Event, None]:
        return self.runner.run_async(
            session_id=session_id, user_id="karley_agent", new_message=new_message
        )

    async def _process_request(
        self,
        new_message: types.Content,
        session_id: str,
        task_updater: TaskUpdater,
    ) -> None:
        session_obj = await self._upsert_session(session_id)
        session_id = session_obj.id

        async for event in self._run_agent(session_id, new_message):
            if event.error_code:
                logger.error(
                    "Karley's agent reported an error: %s (%s)",
                    event.error_message,
                    event.error_code,
                )
                await task_updater.failed(
                    message=task_updater.new_agent_message(
                        convert_genai_parts_to_a2a(
                            [types.Part(text=event.error_message or event.error_code)]
                        )
                    )
                )
                return
            if event.is_final_response():
                parts = convert_genai_parts_to_a2a(
                    event.content.parts if event.content and event.content.parts else []
                )
                logger.debug("Yielding final response: %s", parts)
                await task_updater.add_artifact(parts)
                await task_updater.complete()
                return
            if not event.get_function_calls():
                logger.debug("Yielding update response")
                await task_updater.update_status(
                    TaskState.TASK_STATE_WORKING,
                    message=task_updater.new_agent_message(
                        convert_genai_parts_to_a2a(
                            event.content.parts
                            if event.content and event.content.parts
                            else []
                        ),
                    ),
                )
            else:
                logger.debug("Skipping event")

        logger.error("Karley's agent ended without producing a final response")
        await task_updater.failed(
            message=task_updater.new_agent_message(
                convert_genai_parts_to_a2a(
                    [types.Part(text="The agent ended without producing a response.")]
                )
            )
        )

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ):
        if not context.task_id or not context.context_id:
            raise ValueError("RequestContext must have task_id and context_id")
        if not context.message:
            raise ValueError("RequestContext must have a message")

        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        if not context.current_task:
            # a2a-sdk requires the first event for a new task to be a full
            # Task, not a TaskStatusUpdateEvent (what updater.submit() sends).
            await event_queue.enqueue_event(
                Task(
                    id=context.task_id,
                    context_id=context.context_id,
                    status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
                    history=[context.message] if context.message else [],
                )
            )
        await updater.start_work()
        try:
            await self._process_request(
                types.UserContent(
                    parts=convert_a2a_parts_to_genai(context.message.parts),
                ),
                context.context_id,
                updater,
            )
        except Exception as e:
            logger.error("Error running Karley's agent: %s", e, exc_info=True)
            await updater.failed(
                message=updater.new_agent_message(
                    convert_genai_parts_to_a2a([types.Part(text=str(e))])
                )
            )

    async def cancel(self, context: RequestContext, event_queue: EventQueue):
        raise UnsupportedOperationError()

    async def _upsert_session(self, session_id: str):
        session = await self.runner.session_service.get_session(
            app_name=self.runner.app_name, user_id="karley_agent", session_id=session_id
        )
        if session is None:
            session = await self.runner.session_service.create_session(
                app_name=self.runner.app_name,
                user_id="karley_agent",
                session_id=session_id,
            )
        if session is None:
            raise RuntimeError(f"Failed to get or create session: {session_id}")
        return session


def convert_a2a_parts_to_genai(parts) -> list[types.Part]:
    """Convert a list of A2A Parts into a list of Google Gen AI Parts."""
    converted = [convert_a2a_part_to_genai_part(part) for part in parts]
    return [part for part in converted if part is not None]


def convert_genai_parts_to_a2a(parts: list[types.Part]) -> list:
    """Convert a list of Google Gen AI Parts into a list of A2A Parts."""
    converted = [convert_genai_part_to_a2a_part(part) for part in parts]
    return [part for part in converted if part is not None]
