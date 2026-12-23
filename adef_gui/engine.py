"""The accepted extraction, run beside the window so that the window never waits.

Every extraction is Adef.extract_file of adef_mcp/server.py: the same checks of the path, the same guarded worker with the common
command in it, the same store. So a result has the same resultId here and in Claude. Nothing here opens a calibration file.
"""
from __future__ import annotations

import asyncio
import contextlib
import pathlib
import queue
import threading
from dataclasses import dataclass

import anyio                                                     # the MCP SDK brings it

from adef_mcp import access
from adef_mcp.access import Refusal


class NotReady(Exception):
    """The message is for the user."""


@dataclass
class Extracted:
    result_id: str
    already_kept: bool
    summary: dict                                                # whole, not shortened as for an AI application
    file: pathlib.Path


class Engine:
    """`answers` holds (done, value, error) for the window's own thread. error is None, an Exception, or CancelledError.

    Cancelling goes through anyio, as in the server: asyncio's own cancel() comes only once, and anyio, which stops the worker
    process in its cleanup, would then wait for the end of the extraction."""

    def __init__(self):
        self.answers, self.adef, self.settings = queue.Queue(), None, None
        self.loop = asyncio.new_event_loop()
        self.tasks, self.scopes, self.closing = set(), set(), False
        threading.Thread(target=self.loop.run_forever, name="adef-engine", daemon=True).start()

    def call(self, make, done):
        """Runs the coroutine that `make()` gives. Returns a function that cancels it, also when it has not begun yet. `done` is told only
        after its cleanup."""
        scope, stopped = [], []

        async def run():
            value, error = None, asyncio.CancelledError()
            with anyio.CancelScope() as own:                     # exists only inside the loop
                scope.append(own)
                self.scopes.add(own)
                if stopped or self.closing:
                    own.cancel()
                try:
                    value, error = await make(), None
                except Exception as e:
                    error = e
            self.scopes.discard(own)
            self.answers.put((done, value, error))

        def start():
            self.tasks.add(task := self.loop.create_task(run()))  # the loop itself holds a task only weakly
            task.add_done_callback(self.tasks.discard)

        def stop():
            stopped.append(True)
            for own in scope:
                own.cancel()
        self.loop.call_soon_threadsafe(start)
        return lambda: self.loop.call_soon_threadsafe(stop)

    async def open(self, config):
        """Loads the settings and asks the registry for the formats."""
        def load():
            try:
                from adef_mcp import server                      # needs the MCP SDK; takes a second
            except SystemExit as e:                              # how server.py tells that a module is missing
                raise NotReady(str(e)) from None
            return server.Adef
        adef_class = await asyncio.to_thread(load)
        settings = access.load_settings(config)
        adef = adef_class(settings)
        formats = (await adef.list_supported_formats())["formats"]
        self.adef, self.settings = adef, settings
        return formats

    async def extract(self, path) -> Extracted:
        answer = await self.adef.extract_file(path)
        result = await self.result(answer["resultId"])
        return Extracted(result.id, answer["alreadyKept"], await asyncio.to_thread(result.summary), self.file_of(result.id))

    async def result(self, result_id):
        return await asyncio.to_thread(self.adef.store.result, result_id)

    def file_of(self, result_id) -> pathlib.Path:
        found = list((pathlib.Path(self.settings.results_dir) / result_id).glob("*/*.json"))
        if len(found) != 1:
            raise Refusal("result-damaged", "the stored result is missing or not complete; extract the file again")
        return found[0]

    def close(self, wait=8):
        """Stops everything that runs or was about to, and waits for its cleanup: the worker process is gone and its folder removed."""
        async def stop():
            self.closing = True
            for scope in list(self.scopes):
                scope.cancel()
            if self.tasks:
                await asyncio.wait(list(self.tasks))
        with contextlib.suppress(TimeoutError):
            asyncio.run_coroutine_threadsafe(stop(), self.loop).result(wait)
        self.loop.call_soon_threadsafe(self.loop.stop)
