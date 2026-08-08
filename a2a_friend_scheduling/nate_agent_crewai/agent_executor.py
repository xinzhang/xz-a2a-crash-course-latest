import asyncio
import logging

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import Part, Task, TaskState, TaskStatus
from a2a.utils.errors import UnsupportedOperationError
from agent import SchedulingAgent

logger = logging.getLogger(__name__)


class SchedulingAgentExecutor(AgentExecutor):
    """AgentExecutor for the scheduling agent."""

    def __init__(self):
        """Initializes the SchedulingAgentExecutor."""
        self.agent = SchedulingAgent()

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Executes the scheduling agent."""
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
                    history=[context.message],
                )
            )

        if self._validate_request(context):
            await updater.failed(
                message=updater.new_agent_message(
                    [Part(text="Invalid request parameters.")]
                )
            )
            return

        await updater.start_work()

        query = context.get_user_input()
        try:
            # CrewAI's invoke() is a blocking call; run it off the event loop
            # so this async server can keep handling other requests.
            result = await asyncio.to_thread(self.agent.invoke, query)
        except Exception as e:
            logger.error("Error invoking Nate's agent: %s", e, exc_info=True)
            await updater.failed(
                message=updater.new_agent_message([Part(text=str(e))])
            )
            return

        await updater.add_artifact([Part(text=result)])
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Handles task cancellation."""
        raise UnsupportedOperationError()

    def _validate_request(self, context: RequestContext) -> bool:
        """Validates the request context."""
        return False
