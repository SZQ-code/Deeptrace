"""Windows-safe Uvicorn entrypoint."""

from __future__ import annotations

import asyncio
import sys

import uvicorn

from deeptrace.api.app import app


def selector_event_loop() -> asyncio.AbstractEventLoop:
    """Build the loop required by psycopg's async Windows support."""
    return asyncio.SelectorEventLoop()


def run() -> None:
    loop = "deeptrace.main:selector_event_loop" if sys.platform == "win32" else "auto"
    uvicorn.run(app, host="127.0.0.1", port=8000, loop=loop)


if __name__ == "__main__":
    run()


__all__ = ["app", "run", "selector_event_loop"]
