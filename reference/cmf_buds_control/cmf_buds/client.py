"""Async session with the buds: framing, state cache, reads and writes.

Runs inside a dedicated asyncio loop (see manager.DeviceManager). State
changes are reported through the ``on_state(key, value)`` callback so a UI
thread can mirror them.
"""

from __future__ import annotations

import asyncio
import logging
import time

from . import device as D
from . import protocol as P

log = logging.getLogger(__name__)

WRITE_PACING = 0.03  # seconds between frames, mirrors ear-web's serial queue
BATTERY_POLL = 15.0  # seconds; the buds also push battery updates on their own


class BudsClient:
    STATE_KEYS = ("battery", "anc", "preset", "custom_eq", "bass", "latency", "firmware", "gestures")

    def __init__(self, transport, on_state=None, on_connection=None, on_raw=None) -> None:
        self._transport = transport
        self._on_state = on_state
        self._on_connection = on_connection
        self._on_raw = on_raw  # (direction, hexstring)
        self._parser = P.StreamParser()
        self._seq = 0
        self._write_lock = asyncio.Lock()
        self._events: dict[str, asyncio.Event] = {key: asyncio.Event() for key in self.STATE_KEYS}
        self.state: dict[str, object] = {key: None for key in self.STATE_KEYS}
        self._battery_task: asyncio.Task | None = None
        self._refresh_task: asyncio.Task | None = None
        self._closed = False
        self._link_lost = False

    # -- lifecycle ---------------------------------------------------------

    async def start(self) -> None:
        self._transport.on_data = self._handle_data
        self._transport.on_closed = self._handle_closed
        await self._transport.open()
        if self._on_connection:
            self._on_connection(True)
        await self.init_device()
        # the buds sometimes drop the link during the init read sequence; do
        # not hand back a dead session that would look "connected" in the UI
        if self._link_lost or self._closed:
            await self.close()
            raise ConnectionError("link lost during init")
        self._battery_task = asyncio.get_running_loop().create_task(self._poll_battery())

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._battery_task:
            self._battery_task.cancel()
            self._battery_task = None
        if self._refresh_task:
            self._refresh_task.cancel()
            self._refresh_task = None
        try:
            await self._transport.close()
        finally:
            if self._on_connection:
                self._on_connection(False)

    def _handle_closed(self) -> None:
        self._link_lost = True
        if self._on_connection:
            self._on_connection(False)

    def bind_connection_callback(self, callback) -> None:
        """Install ``(alive: bool) -> None``, replacing the constructor one.

        The manager binds this *after* construction so the callback can carry
        the client's identity and ignore late notifications from old sessions.
        """
        self._on_connection = callback

    # -- plumbing ----------------------------------------------------------

    def _next_seq(self) -> int:
        self._seq = P.SEQ_MIN if self._seq >= P.SEQ_MAX else self._seq + 1
        return self._seq

    async def _send(self, cmd: int, payload: bytes = b"") -> None:
        frame = P.build_frame(cmd, payload, self._next_seq())
        if self._on_raw:
            self._on_raw("tx", frame.hex(" "))
        async with self._write_lock:
            await self._transport.write(frame)
            await asyncio.sleep(WRITE_PACING)

    def _handle_data(self, data: bytes) -> None:
        if self._on_raw:
            self._on_raw("rx", data.hex(" "))
        for cmd, payload in self._parser.feed(data):
            self._dispatch(cmd, payload)

    def _publish(self, key: str, value: object) -> None:
        self.state[key] = value
        event = self._events.get(key)
        if event:
            event.set()
        if self._on_state:
            self._on_state(key, value)

    def _dispatch(self, cmd: int, payload: bytes) -> None:
        if cmd in (P.Push.BATTERY, P.Push.BATTERY_ALT):
            self._publish("battery", P.parse_battery(payload))
        elif cmd in (P.Push.STATUS, P.Push.STATUS_ALT):
            # docking/undocking or opening the case changes which devices are
            # present (the case is only reported while a bud is docked), so
            # take this push as a cue to re-read the full snapshot
            self._schedule_battery_refresh()
        elif cmd in (P.Push.ANC, P.Push.ANC_ALT, P.Push.ANC_RESP):
            self._publish("anc", P.parse_anc(payload))
        elif cmd in (P.Push.EQ_PRESET_RESP, P.Push.LISTENING_MODE_RESP):
            self._publish("preset", P.parse_preset(payload))
        elif cmd == P.Push.CUSTOM_EQ_RESP:
            self._publish("custom_eq", P.parse_custom_eq(payload))
        elif cmd == P.Push.BASS_RESP:
            enabled, wire = P.parse_bass(payload)
            self._publish("bass", (enabled, D.bass_stop(wire)))
        elif cmd == P.Push.LATENCY_RESP:
            self._publish("latency", P.parse_latency(payload))
        elif cmd == P.Push.FIRMWARE_RESP:
            self._publish("firmware", P.parse_firmware(payload))
        elif cmd in (P.Push.GESTURES_RESP, P.Push.GESTURES_READ_RESP):
            self._publish("gestures", P.parse_gestures(payload))
        elif cmd == P.Push.IN_EAR_RESP:
            self._publish("in_ear", P.parse_in_ear(payload))
        else:
            log.debug("unhandled push cmd=0x%04X payload=%s", cmd, payload.hex(" "))

    async def _read_state(self, key: str, cmd: int, timeout: float = 1.5):
        """Send a GET and wait for the matching state to arrive."""
        event = self._events[key]
        event.clear()
        await self._send(cmd)
        try:
            await asyncio.wait_for(event.wait(), timeout)
        except asyncio.TimeoutError:
            log.warning("no response for %s (cmd 0x%04X)", key, cmd)
        return self.state[key]

    # -- device init -------------------------------------------------------

    async def init_device(self) -> None:
        """Startup sequence, mirroring ear-web's initDevice (B185 path)."""
        try:
            await self._read_state("battery", P.Cmd.BATTERY_READ)
            await asyncio.sleep(0.1)
            await self._read_state("preset", P.Cmd.LISTENING_MODE_READ)
            await asyncio.sleep(0.1)
            await self._read_state("custom_eq", P.Cmd.CUSTOM_EQ_READ)
            await asyncio.sleep(0.1)
            await self._read_state("firmware", P.Cmd.FIRMWARE_READ)
            await asyncio.sleep(0.1)
            await self._send(P.Cmd.TIME_SET, P.build_time_set())
            await asyncio.sleep(0.1)
            await self._read_state("latency", P.Cmd.LATENCY_READ)
            await asyncio.sleep(0.1)
            await self._read_state("gestures", P.Cmd.GESTURES_READ)
            await asyncio.sleep(0.1)
            await self._read_state("anc", P.Cmd.ANC_READ)
            await asyncio.sleep(0.1)
            await self._read_state("bass", P.Cmd.BASS_READ)
        except Exception:
            log.exception("init sequence failed")

    async def _poll_battery(self) -> None:
        try:
            while True:
                await asyncio.sleep(BATTERY_POLL)
                await self._send(P.Cmd.BATTERY_READ)
        except asyncio.CancelledError:
            pass
        except Exception:
            log.exception("battery poll failed")

    # -- public setters ------------------------------------------------------

    async def set_anc(self, mode: str, strength: str | None = None) -> None:
        wire = D.ANC_MODE_TO_WIRE.get((mode, strength), D.ANC_OFF)
        await self._send(P.Cmd.ANC_SET, P.build_anc_set(wire))
        await asyncio.sleep(0.25)
        await self._read_state("anc", P.Cmd.ANC_READ)

    async def set_preset(self, name: str) -> None:
        code = D.PRESETS.get(name, D.PRESET_DIRAC)
        await self._send(P.Cmd.LISTENING_MODE_SET, P.build_preset_set(code))
        await asyncio.sleep(0.25)
        await self._read_state("preset", P.Cmd.LISTENING_MODE_READ)
        if code == D.PRESET_CUSTOM:
            await asyncio.sleep(0.2)
            await self._read_state("custom_eq", P.Cmd.CUSTOM_EQ_READ)

    async def set_custom_eq(self, gains: dict[str, int]) -> None:
        await self._send(P.Cmd.CUSTOM_EQ_SET, P.build_custom_eq_set(gains))
        await asyncio.sleep(0.25)
        await self._read_state("custom_eq", P.Cmd.CUSTOM_EQ_READ)

    async def set_bass(self, stop: int) -> None:
        stop = max(0, min(2, int(stop)))
        await self._send(
            P.Cmd.BASS_SET,
            P.build_bass_set(enabled=stop > 0, wire_level=D.bass_wire_level(stop)),
        )
        await asyncio.sleep(0.25)
        await self._read_state("bass", P.Cmd.BASS_READ)

    async def set_low_latency(self, enabled: bool) -> None:
        await self._send(P.Cmd.LATENCY_SET, P.build_latency_set(enabled))
        await asyncio.sleep(0.25)
        await self._read_state("latency", P.Cmd.LATENCY_READ)

    async def ring(self, side: str, on: bool) -> None:
        device_id = D.BATTERY_IDS.get(side, D.DEVICE_LEFT)
        await self._send(P.Cmd.RING_SET, P.build_ring_set(device_id, on))

    async def set_gesture(self, side: str, gesture_key: str, action_key: str) -> None:
        device_id = D.DEVICE_LEFT if side == "left" else D.DEVICE_RIGHT
        gesture_type = D.GESTURE_TYPES[gesture_key]
        action = D.GESTURE_ACTIONS.get(action_key, 1)
        await self._send(
            P.Cmd.GESTURES_SET, P.build_gesture_set(device_id, gesture_type, action)
        )
        await asyncio.sleep(0.25)
        await self._read_state("gestures", P.Cmd.GESTURES_READ)

    async def read_battery(self) -> None:
        await self._send(P.Cmd.BATTERY_READ)

    def _schedule_battery_refresh(self) -> None:
        """Re-read battery after a device-status push (single flight)."""
        if self._closed:
            return
        if self._refresh_task is not None and not self._refresh_task.done():
            return
        self._refresh_task = asyncio.get_running_loop().create_task(
            self._refresh_battery()
        )

    async def _refresh_battery(self) -> None:
        try:
            await self.read_battery()
        except Exception:
            log.debug("battery refresh after status push failed", exc_info=True)
