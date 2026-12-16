"""Cancellation boundaries for work that cannot be stopped midway."""

import asyncio
from collections.abc import Coroutine
from typing import Any


async def finish_on_cancel[T](job: Coroutine[Any, Any, T]) -> T:
    """Keep the caller's lock or semaphore until a started worker finishes.

    Args:
        job: A bounded render or persistence operation that owns the resource.

    Returns:
        The result of the job.

    Raises:
        asyncio.CancelledError: The caller was cancelled while waiting.
    """
    task = asyncio.create_task(job)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise
