import asyncio
import logging
from concurrent.futures import Future

from .websocket_manager import ConnectionManager

logger = logging.getLogger(__name__)


class EventDispatcher:
    def __init__(
        self, manager: ConnectionManager, loop: asyncio.AbstractEventLoop
    ) -> None:
        self.manager = manager
        self.loop = loop

    def dispatch(self, message: dict) -> None:
        if self.loop.is_closed():
            logger.warning("Cannot dispatch event: event loop is closed")
            return None
        coroutine = self.manager.broadcast(message)
        try:
            res = asyncio.run_coroutine_threadsafe(coroutine, self.loop)

        except RuntimeError:
            coroutine.close()
            logger.exception("Failed to schedule broadcast")
            return None
        res.add_done_callback(self._handle_result)

    def _handle_result(self, future: Future) -> None:
        if future.cancelled():
            return
        exception = future.exception()
        if exception is not None:
            logger.error("Broadcast failed: %s", exception)
