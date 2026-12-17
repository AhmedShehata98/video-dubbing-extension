"""Stops the work of a request whose client has gone away."""

import asyncio
from collections.abc import Coroutine
from concurrent.futures import TimeoutError as FutureTimeout
from contextlib import asynccontextmanager
from contextvars import ContextVar
from threading import Event, Thread
from typing import Any, TypeVar

from fastapi import Request

POLL_SECONDS = 0.2

Result = TypeVar("Result")

_cancelled: ContextVar[Event | None] = ContextVar("cancelled", default=None)

# One long-lived loop: the LLM's async HTTP client must not move between loops.
_loop = asyncio.new_event_loop()
Thread(target=_loop.run_forever, daemon=True, name="cancellable-calls").start()


class Cancelled(Exception):
    """The client gave up on the request."""


def raise_if_cancelled() -> None:
    event = _cancelled.get()
    if event and event.is_set():
        raise Cancelled()


def run_cancellable(call: Coroutine[Any, Any, Result]) -> Result:
    """Wait for the call from a worker thread. Cancelling closes its connection."""

    future = asyncio.run_coroutine_threadsafe(call, _loop)
    while True:
        try:
            return future.result(timeout=POLL_SECONDS)
        except FutureTimeout:
            if future.done():
                raise  # the call itself timed out
            try:
                raise_if_cancelled()
            except Cancelled:
                future.cancel()
                raise


@asynccontextmanager
async def cancel_on_disconnect(connection: Request):
    """Threads started inside this block see when the client disconnects."""

    event = Event()

    async def watch() -> None:
        while not await connection.is_disconnected():
            await asyncio.sleep(POLL_SECONDS)
        event.set()

    watcher = asyncio.create_task(watch())
    token = _cancelled.set(event)
    try:
        yield
    finally:
        _cancelled.reset(token)
        watcher.cancel()
