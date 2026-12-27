"""DeviceManager: owns the asyncio loop thread, connects, reconnects.

The Qt UI talks to it with plain methods; it reports back through plain
callbacks which the UI wires to Qt signals. Everything async happens on the
manager's own loop, so no Qt object is ever touched from there.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import traceback

from .client import BudsClient
from .transport import WinrtRfcommTransport, resolve_target

log = logging.getLogger(__name__)

RECONNECT_DELAY = 5.0


class DeviceManager:
    def __init__(self, address: int | None = None, name_hint: str | None = None) -> None:
        self._address = address
        self._name_hint = name_hint
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._client: BudsClient | None = None
        self._running = False
        self._want_connection = False
        self._connect_task: asyncio.Task | None = None

        # callbacks (set by the UI / CLI)
        self.on_state = None          # (key, value)
        self.on_status = None         # (status: str, detail: str)
        self.on_raw = None            # (direction, hex)
        self._auto_connect = False

    # -- threading ---------------------------------------------------------

    def start(self, auto_connect: bool = True) -> None:
        if self._running:
            return
        self._running = True
        self._auto_connect = auto_connect
        self._thread = threading.Thread(target=self._run, name="cmf-buds-io", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._running = False
        self._want_connection = False
        if self._loop is not None:
            if self._client is not None:
                asyncio.run_coroutine_threadsafe(self._client.close(), self._loop)
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=3)
        self._thread = None
        self._loop = None
        self._client = None

    def _run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        try:
            # connect() is safe from the loop thread itself, so the auto-connect
            # request can be issued here without the _loop race
            if self._auto_connect:
                self.connect(self._address, self._name_hint)
            loop.run_forever()
        finally:
            pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
            if pending:
                loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True)
                )
            loop.close()

    # -- public API --------------------------------------------------------

    def connect(self, address: int | None = None, name_hint: str | None = None) -> None:
        if self._loop is None:
            return
        if address is not None:
            self._address = address
        if name_hint is not None:
            self._name_hint = name_hint
        self._want_connection = True
        if self._connect_task is not None and not self._connect_task.done():
            return  # a connect/retry loop is already running
        self._connect_task = asyncio.run_coroutine_threadsafe(self._connect_flow(), self._loop)

    def disconnect(self) -> None:
        self._want_connection = False
        if self._loop is not None and self._client is not None:
            client = self._client
            self._client = None
            asyncio.run_coroutine_threadsafe(client.close(), self._loop)

    def submit(self, coro) -> None:
        if self._loop is not None and self._client is not None:
            future = asyncio.run_coroutine_threadsafe(coro, self._loop)
            future.add_done_callback(self._report_submit_result)

    @staticmethod
    def _report_submit_result(future) -> None:
        try:
            exc = future.exception()
        except Exception:  # cancelled
            return
        if exc is not None:
            log.error("submitted task failed: %r", exc)

    @property
    def client(self) -> BudsClient | None:
        return self._client

    @property
    def state(self) -> dict:
        return self._client.state if self._client else {}

    # -- internals -----------------------------------------------------------

    def _emit_status(self, status: str, detail: str = "") -> None:
        if self.on_status:
            self.on_status(status, detail)

    def _emit_state(self, key: str, value) -> None:
        if self.on_state:
            self.on_state(key, value)

    def _emit_raw(self, direction: str, data: str) -> None:
        if self.on_raw:
            self.on_raw(direction, data)

    async def _connect_flow(self) -> None:
        detail = ""
        while self._running and self._want_connection:
            self._emit_status("connecting", detail)
            try:
                target = await resolve_target(self._address, self._name_hint)
                self._address = target.address
                self._name_hint = target.name
                transport = WinrtRfcommTransport(target.address)
                client = BudsClient(
                    transport,
                    on_state=self._emit_state,
                    on_raw=self._emit_raw,
                )
                client.bind_connection_callback(
                    lambda alive, c=client: self._on_client_connection(c, alive)
                )
                await client.start()
                self._client = client
                self._emit_status("connected", target.name)
                return
            except Exception as exc:
                detail = _summarize(exc)
                log.debug("connect failed: %s", detail)
                if not (self._running and self._want_connection):
                    break
                self._emit_status("retrying", detail)
                await asyncio.sleep(RECONNECT_DELAY)
        self._emit_status("disconnected", detail)

    def _on_client_connection(self, client: BudsClient, alive: bool) -> None:
        if alive:
            return
        if self._client is not None and client is not self._client:
            return  # late notification from a previous session
        self._client = None
        self._emit_status("disconnected", "link lost")
        if self._want_connection and self._running and self._loop is not None:
            if self._connect_task is None or self._connect_task.done():
                self._connect_task = asyncio.run_coroutine_threadsafe(
                    self._connect_flow(), self._loop
                )


def _summarize(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    if "No such interface supported" in text or "ElementNotFound" in text:
        text = "SPP service unreachable - take the buds out of the case and try again"
    return text[:180]
