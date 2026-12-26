"""Streams the stages of a running turn. Kept in memory, so it needs a single server process."""

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import owned_session
from app.persistence.models import Session

router = APIRouter(prefix="/api/sessions/{session_id}/events", tags=["Sessions"])

Stage = Literal["safety", "understanding", "writing", "done", "error"]
Subscriber = tuple[asyncio.AbstractEventLoop, asyncio.Queue[Stage]]

# A stream with no event for this long is closed.
STREAM_IDLE_S = 30.0

subscribers: defaultdict[UUID, set[Subscriber]] = defaultdict(set)


def publish(session_id: UUID, stage: Stage) -> None:
    """Safe to call from the worker thread that runs a turn."""
    for loop, queue in tuple(subscribers.get(session_id, ())):
        loop.call_soon_threadsafe(queue.put_nowait, stage)


@contextmanager
def reporting_outcome(session_id: UUID) -> Iterator[None]:
    """Ends every stream of the session with `done`, or with `error` if the block raises."""
    try:
        yield
    except Exception:
        publish(session_id, "error")
        raise
    publish(session_id, "done")


def _unsubscribe(session_id: UUID, subscriber: Subscriber) -> None:
    subscribers[session_id].discard(subscriber)
    if not subscribers[session_id]:
        del subscribers[session_id]


async def _stream(session_id: UUID, subscriber: Subscriber) -> AsyncIterator[str]:
    _, queue = subscriber
    try:
        stage = None
        while stage not in ("done", "error"):
            stage = await asyncio.wait_for(queue.get(), STREAM_IDLE_S)
            yield f"event: {stage}\ndata: {{}}\n\n"
    except TimeoutError:
        return
    finally:
        _unsubscribe(session_id, subscriber)


@router.get("", response_class=StreamingResponse)
async def stream_events(session: Session = Depends(owned_session)) -> StreamingResponse:
    """Open this before sending a turn. The stream closes when the turn is over."""
    # Registered before the headers go out, so no stage is missed once the client sees them.
    subscriber: Subscriber = (asyncio.get_running_loop(), asyncio.Queue())
    subscribers[session.id].add(subscriber)
    return StreamingResponse(
        _stream(session.id, subscriber),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
