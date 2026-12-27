"""Byte-level serial protocol for Nothing / CMF earbuds.

Ported from the reverse-engineered protocol in radiance-project/ear-web
(AGPL-3.0), cross-validated against SoaOaoS/something-x and maniacx/BudsLink.

Transport: Bluetooth Classic SPP (RFCOMM). Every frame has the layout

    [0x55][0x60 0x01][cmd_lo cmd_hi][len][0x00][seq][payload...][crc_lo crc_hi]

* cmd is a little-endian uint16
* len is the payload length (one byte, so payload <= 255 bytes)
* seq is a frame sequence number (the buds ignore nothing about it, but we
  mirror ear-web's 1..249 wrap-around behaviour)
* crc is CRC-16/MODBUS (init 0xFFFF, poly 0xA001 reflected), little-endian.

The buds silently drop any frame whose CRC does not verify, so framing has to
be exact.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from enum import IntEnum

SOF = 0x55
CTRL_LO = 0x60
CTRL_HI = 0x01
HEADER_LEN = 8
CRC_LEN = 2
SEQ_MIN = 1
SEQ_MAX = 249  # ear-web wraps at 250


class Cmd(IntEnum):
    """Request command ids (what we send)."""

    # BudsLink's BATTERY_GET for the Nothing family. The B185 answers this
    # with 0x4007; ear-web's 0xBFC7 read is silently ignored on this model
    # (verified live), which is why the UI used to wait for a push forever.
    BATTERY_READ = 0xC007
    ANC_READ = 0xC01E
    ANC_SET = 0xF00F
    EQ_PRESET_READ = 0xC01F  # legacy preset models
    EQ_PRESET_SET = 0xF010  # legacy preset models
    LISTENING_MODE_READ = 0xC050  # 2-series models (B172/B179/B184/B185/...)
    LISTENING_MODE_SET = 0xF01D
    CUSTOM_EQ_READ = 0xC044
    CUSTOM_EQ_SET = 0xF041
    BASS_READ = 0xC04E
    BASS_SET = 0xF051
    LATENCY_READ = 0xC041
    LATENCY_SET = 0xF040
    FIRMWARE_READ = 0xC042
    TIME_SET = 0xF04A
    # find-my-buds; ear-web's ringBuds() -> send(61442, [bud, on]) = 0xF002
    RING_SET = 0xF002
    GESTURES_READ = 0xC018
    GESTURES_SET = 0xF043
    IN_EAR_READ = 0xC00E
    IN_EAR_SET = 0xF044


class Push(IntEnum):
    """Response / notification command ids (what the buds send back)."""

    BATTERY = 0xE001
    BATTERY_ALT = 0x4007
    # device-status push (a bud docked/undocked, case opened, wear change).
    # Its payload has stale placeholders, so it is only used as a trigger to
    # re-read the battery snapshot (mirrors something-x's EVT_STATUS handling).
    STATUS = 0xE002
    STATUS_ALT = 0x6002
    ANC = 0xE003
    ANC_ALT = 0x6003
    ANC_RESP = 0x401E
    EQ_PRESET_RESP = 0x401F
    LISTENING_MODE_RESP = 0x4050
    CUSTOM_EQ_RESP = 0x4044
    BASS_RESP = 0x404E
    LATENCY_RESP = 0x4041
    FIRMWARE_RESP = 0x4042
    GESTURES_RESP = 0x4008
    GESTURES_READ_RESP = 0x4018  # direct reply to 0xC018 (request & 0x7FFF)
    IN_EAR_RESP = 0x400E


def crc16_modbus(data: bytes) -> int:
    """CRC-16/MODBUS: init 0xFFFF, reflected poly 0xA001, no final xor."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def build_frame(cmd: int, payload: bytes = b"", seq: int = 1) -> bytes:
    """Serialise one command frame."""
    if len(payload) > 255:
        raise ValueError("payload too long for one frame")
    head = bytearray(
        [
            SOF,
            CTRL_LO,
            CTRL_HI,
            cmd & 0xFF,
            (cmd >> 8) & 0xFF,
            len(payload),
            0x00,
            seq & 0xFF,
        ]
    )
    body = bytes(head) + payload
    crc = crc16_modbus(body)
    return body + bytes([crc & 0xFF, (crc >> 8) & 0xFF])


class StreamParser:
    """Incremental frame parser.

    Mirrors ear-web's read loop: frames are located by the 0x55 sync byte,
    the control pair and the length byte. ear-web accepts *any* 0x55 header
    (it never inspects bytes 1-2), and the buds use two pairs in practice:

    * ``55 60 01`` -- replies to requests and most pushes
    * ``55 20 00`` -- unsolicited pushes, e.g. an ANC change made with the
      earbud's tap-and-hold gesture

    The buds' reply CRC does not follow the request CRC scheme (verified
    live: replies arrive with CRCs that match no CRC-16/MODBUS variant over
    the frame body), and ear-web itself never validates incoming CRCs -- so
    neither do we. The RFCOMM socket is reliable; the length byte provides
    framing.
    """

    CONTROL_PAIRS = ((CTRL_LO, CTRL_HI), (0x20, 0x00))

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        self._buf += data
        frames: list[tuple[int, bytes]] = []
        while True:
            start = self._buf.find(SOF)
            if start < 0:
                self._buf.clear()
                break
            if start:
                del self._buf[:start]
            if len(self._buf) < HEADER_LEN:
                break
            if (self._buf[1], self._buf[2]) not in self.CONTROL_PAIRS:
                del self._buf[:1]  # resync: not a frame we understand
                continue
            length = self._buf[5]
            total = HEADER_LEN + length + CRC_LEN
            if len(self._buf) < total:
                break
            cmd = self._buf[3] | (self._buf[4] << 8)
            payload = bytes(self._buf[HEADER_LEN:HEADER_LEN + length])
            frames.append((cmd, payload))
            del self._buf[:total]
        return frames


# --------------------------------------------------------------------------
# Payload builders
# --------------------------------------------------------------------------


def build_anc_set(wire_value: int) -> bytes:
    return bytes([0x01, wire_value & 0xFF, 0x00])


def build_preset_set(preset: int) -> bytes:
    """Preset / listening-mode payload, shared by EQ_PRESET_SET and
    LISTENING_MODE_SET."""
    return bytes([preset & 0xFF, 0x00])


def build_bass_set(enabled: bool, wire_level: int) -> bytes:
    return bytes([0x01 if enabled else 0x00, wire_level & 0xFF])


def build_latency_set(enabled: bool) -> bytes:
    return bytes([0x01 if enabled else 0x02, 0x00])


def build_ring_set(device: int, on: bool) -> bytes:
    return bytes([device & 0xFF, 0x01 if on else 0x00])


def build_gesture_set(device: int, gesture_type: int, action: int, button: int = 1) -> bytes:
    return bytes([0x01, device & 0xFF, button & 0xFF, gesture_type & 0xFF, action & 0xFF])


def build_time_set(epoch_seconds: int | None = None) -> bytes:
    return struct.pack(">I", int(epoch_seconds if epoch_seconds is not None else time.time()))


def _f32_le(value: float) -> bytes:
    return struct.pack("<f", float(value))


def build_custom_eq_set(gains: dict[str, int]) -> bytes:
    """3-band custom EQ packet.

    ``gains`` maps band name -> gain in dB (-6..+6). The wire order of bands
    is [PEAK/mid @980Hz, HIGH_SHELF/treble @6.9kHz, LOW_SHELF/bass @140Hz]
    (verified against ear-web's setCustomEQ_BT). Layout:
    [band_count][total_gain f32][band... x13 bytes][9 zero bytes tail padding],
    where each band is [filter_type][gain f32][freq f32][q f32] little-endian,
    with total_gain = -max(0, max band gain) (ear-web createEQPacket).
    NOTE: the read response (0x4044) uses band order [bass, mid, treble].
    """
    from .device import EQ_BANDS  # local import to avoid cycles

    total_gain = -max(0, max(gains.get(name, 0) for name in gains))
    packet = bytearray()
    packet.append(3)
    packet += _f32_le(total_gain)
    for name in ("mid", "treble", "bass"):
        freq, q, filter_type = EQ_BANDS[name]
        packet.append(filter_type)
        packet += _f32_le(float(gains.get(name, 0)))
        packet += _f32_le(float(freq))
        packet += _f32_le(float(q))
    packet += b"\x00" * 9  # tail padding, mirrors ear-web's createEQPacket
    return bytes(packet)


# --------------------------------------------------------------------------
# Payload parsers
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class BatteryInfo:
    level: int  # 0..100
    charging: bool


_BATTERY_DEVICE_IDS = {0x02: "left", 0x03: "right", 0x04: "case", 0x06: "stereo"}


def parse_battery(payload: bytes) -> dict[str, BatteryInfo]:
    out: dict[str, BatteryInfo] = {}
    if not payload:
        return out
    count = payload[0]
    for i in range(count):
        base = 1 + i * 2
        if base + 1 >= len(payload):
            break
        key = _BATTERY_DEVICE_IDS.get(payload[base])
        if key is None:
            continue
        raw = payload[base + 1]
        out[key] = BatteryInfo(level=raw & 0x7F, charging=bool(raw & 0x80))
    return out


def parse_anc(payload: bytes) -> int:
    """ANC wire value from a push or read reply.

    B185 uses two payload shapes (both verified live):

    * push (0xE003 / 0x6003): ``[enabled, wire, 0x00]``
    * read reply (0x401E):   ``[0x02, 0x01, 0x00, enabled, wire, 0x00]``

    The read reply's 6-byte form is easy to misread: payload[1] is a constant
    ``0x01`` (it looks like "NC high" forever), while the actual mode byte is
    payload[4] -- confirmed by setting off/transparency/high and watching only
    that byte change (05 / 07 / 01).
    """
    if len(payload) >= 6 and payload[0] == 0x02:
        return payload[4]
    return payload[1] if len(payload) > 1 else 0


def parse_preset(payload: bytes) -> int:
    return payload[0] if payload else 0


def parse_bass(payload: bytes) -> tuple[bool, int]:
    if len(payload) < 2:
        return False, 0
    return bool(payload[0]), payload[1]


def parse_latency(payload: bytes) -> bool:
    return bool(payload and payload[0] == 0x01)


def parse_firmware(payload: bytes) -> str:
    return payload.decode("ascii", errors="replace").strip("\x00").strip()


def parse_custom_eq(payload: bytes) -> dict[str, float] | None:
    """Custom EQ read response.

    Layout (verified live on B185): [band_count][total_gain f32][band...],
    each band 13 bytes: [filter_type][gain f32][freq f32][q f32]. Band order
    is bass (LOW_SHELF, 140 Hz), mid (PEAK, 980 Hz), treble (HIGH_SHELF,
    6900 Hz) -- note this differs from the SET packet order [mid, treble,
    bass].
    """
    if len(payload) < 5:
        return None
    count = payload[0]
    bands: dict[str, float] = {}
    order = ("bass", "mid", "treble")
    offset = 5
    for i in range(count):
        if offset + 13 > len(payload):
            break
        gain = struct.unpack_from("<f", payload, offset + 1)[0]
        if i < len(order):
            bands[order[i]] = round(gain, 1)
        offset += 13
    return bands


def parse_gestures(payload: bytes) -> list[tuple[int, int, int, int]]:
    """Return [(device, button, gesture_type, action), ...]."""
    if not payload:
        return []
    count = payload[0]
    out = []
    for i in range(count):
        base = 1 + i * 4
        if base + 3 >= len(payload):
            break
        out.append((payload[base], payload[base + 1], payload[base + 2], payload[base + 3]))
    return out


def parse_in_ear(payload: bytes) -> bool:
    return len(payload) > 2 and payload[2] == 0x01
