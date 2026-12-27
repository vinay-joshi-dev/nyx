"""Standalone background worker process consuming Nyx research jobs from Redis."""

import asyncio
import logging
import signal
import uuid

from app.core.logging import configure_logging
from app.services.event_bus import broker
from app.services.research_runner import execute_research_session

logger = logging.getLogger("nyx.worker")


async def worker_loop(stop_event: asyncio.Event) -> None:
    """Continuously poll the job queue and execute research sessions."""
    logger.info("Nyx research worker started")
    while not stop_event.is_set():
        job = await broker.dequeue_job(timeout_seconds=2)
        if not job:
            continue
        try:
            session_id = uuid.UUID(str(job["session_id"]))
            resume = bool(job.get("resume", False))
            approve_plan = bool(job.get("approve_plan", False))
            logger.info("Processing job for session %s (resume=%s)", session_id, resume)
            await execute_research_session(
                session_id,
                resume=resume,
                approve_plan=approve_plan,
            )
        except Exception as exc:
            logger.exception("Worker job error: %s", exc)
    logger.info("Nyx research worker stopped cleanly")


def main() -> None:
    configure_logging()
    stop_event = asyncio.Event()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    try:
        loop.run_until_complete(worker_loop(stop_event))
    finally:
        loop.close()


if __name__ == "__main__":
    main()
