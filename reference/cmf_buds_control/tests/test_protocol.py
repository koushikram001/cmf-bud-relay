"""Protocol tests: framing, CRC, parsers. Golden values cross-checked against
the ear-web reference implementation and the standard CRC-16/MODBUS check
value for b"123456789" (0x4B37)."""

import struct

from cmf_buds import device as D
from cmf_buds import protocol as P


# independent, table-driven CRC-16/MODBUS reference
def _make_table() -> list[int]:
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
        table.append(c)
    return table


_TABLE = _make_table()


def crc_ref(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc = (crc >> 8) ^ _TABLE[(crc ^ byte) & 0xFF]
    return crc


def test_crc_matches_standard_check_value():
    assert P.crc16_modbus(b"123456789") == 0x4B37


def test_crc_matches_independent_implementation():
    data = bytes.fromhex("55 60 01 c7 bf 00 00 05".replace(" ", ""))
    assert P.crc16_modbus(data) == crc_ref(data)


def test_frame_layout():
    frame = P.build_frame(P.Cmd.ANC_SET, P.build_anc_set(D.ANC_NC_ADAPTIVE), seq=1)
    assert frame == bytes.fromhex("55 60 01 0f f0 03 00 01 01 04 00 fa 87".replace(" ", ""))
    assert frame[0] == P.SOF
    assert frame[3] | (frame[4] << 8) == int(P.Cmd.ANC_SET)
    assert frame[5] == 3  # payload length
    assert frame[7] == 1  # seq
    assert frame[8:11] == b"\x01\x04\x00"
    crc = frame[11] | (frame[12] << 8)
    assert crc == crc_ref(frame[:11])


def test_seq_wraps_at_249():
    client_seq = 249
    # mirror client behaviour
    client_seq = P.SEQ_MIN if client_seq >= P.SEQ_MAX else client_seq + 1
    assert client_seq == 1


def test_parser_round_trip_single_frame():
    payload = P.build_anc_set(D.ANC_TRANSPARENCY)
    frame = P.build_frame(P.Cmd.ANC_SET, payload, seq=7)
    parser = P.StreamParser()
    out = parser.feed(frame)
    assert out == [(int(P.Cmd.ANC_SET), payload)]


def test_parser_reassembles_split_frames():
    payloads = [P.build_preset_set(D.PRESET_POP), P.build_bass_set(True, 4)]
    frames = b"".join(
        [
            P.build_frame(P.Cmd.LISTENING_MODE_SET, payloads[0], seq=1),
            P.build_frame(P.Cmd.BASS_SET, payloads[1], seq=2),
        ]
    )
    parser = P.StreamParser()
    # feed in awkward chunks
    out = []
    for chunk in (frames[:5], frames[5:11], frames[11:]):
        out += parser.feed(chunk)
    assert out == [
        (int(P.Cmd.LISTENING_MODE_SET), payloads[0]),
        (int(P.Cmd.BASS_SET), payloads[1]),
    ]


def test_parser_skips_noise_and_resyncs():
    good = P.build_frame(P.Cmd.BATTERY_READ, b"", seq=3)
    parser = P.StreamParser()
    out = parser.feed(b"\x00\xffnoise\x55\x00\x00" + good)
    assert out == [(int(P.Cmd.BATTERY_READ), b"")]


def test_parser_resyncs_on_corrupt_header():
    good = P.build_frame(P.Cmd.FIRMWARE_READ, b"1.0.0", seq=9)
    corrupt = bytearray(good)
    corrupt[1] = 0x99  # break the control pair -> header invalid
    parser = P.StreamParser()
    out = parser.feed(bytes(corrupt) + good)
    assert out == [(int(P.Cmd.FIRMWARE_READ), b"1.0.0")]


# -- real captured frames from CMF Buds 2a (B185), live session -------------
# These are byte-for-byte captures; the buds' reply CRCs do not verify under
# CRC-16/MODBUS (see StreamParser docstring), which is why the parser must
# accept them on header+len alone.

CAPTURED_PRESET_RESP = bytes.fromhex("556001504001000204be83")
CAPTURED_LATENCY_RESP = bytes.fromhex("5560014140010006023e81")
# verbatim capture from the live log: payload b"1.0.1.60" (8 chars, no NUL)
CAPTURED_FIRMWARE_RESP = bytes.fromhex("5560014240080004312e302e312e3630d866")
# verbatim capture from the live log (54 bytes, payload 44)
CAPTURED_CUSTOM_EQ_RESP = bytes.fromhex(
    "55600144402c000303" + "00" * 17 + "01" + "00" * 12 + "02" + "00" * 12 + "a9be"
)


def test_parser_accepts_real_buds_replies():
    parser = P.StreamParser()
    out = parser.feed(
        CAPTURED_PRESET_RESP
        + CAPTURED_LATENCY_RESP
        + CAPTURED_FIRMWARE_RESP
        + CAPTURED_CUSTOM_EQ_RESP
    )
    assert out == [
        (0x4050, b"\x04"),  # listening mode = vocals (4)
        (0x4041, b"\x02"),  # low latency off
        (0x4042, b"1.0.1.60"),  # firmware, len byte 8 = the 8 version chars
        (0x4044, bytes.fromhex("03" + "00" * 17 + "01" + "00" * 12 + "02" + "00" * 12)),
    ]


def test_parse_firmware_from_real_capture():
    assert P.parse_firmware(b"1.0.1.60") == "1.0.1.60"


def test_parse_custom_eq_from_real_capture():
    payload = CAPTURED_CUSTOM_EQ_RESP[8:-2]
    bands = P.parse_custom_eq(payload)
    assert bands is not None
    assert bands == {"bass": 0.0, "mid": 0.0, "treble": 0.0}  # untouched factory EQ


def test_parse_custom_eq_read_order():
    # live-verified read layout: [bass 140Hz][mid 980Hz][treble 6900Hz],
    # each band [filter_type][gain f32][freq f32][q f32]
    import math

    def band(ftype: int, gain: float, freq: float, q: float) -> bytes:
        return struct.pack("<Bfff", ftype, gain, freq, q)

    payload = struct.pack("<Bf", 3, -5.0) + band(0, 3.0, 140.0, 0.8) + band(1, 5.0, 980.0, 0.7) + band(2, -6.0, 6900.0, 1.0)
    bands = P.parse_custom_eq(payload)
    assert bands == {"bass": 3.0, "mid": 5.0, "treble": -6.0}
    assert all(math.isfinite(v) for v in bands.values())


def test_battery_parse():
    payload = bytes([3, 0x02, 0x45, 0x03, 0x47 | 0x80, 0x04, 0x5A])
    info = P.parse_battery(payload)
    assert info["left"] == P.BatteryInfo(level=0x45, charging=False)
    assert info["right"] == P.BatteryInfo(level=0x47, charging=True)
    assert info["case"] == P.BatteryInfo(level=0x5A, charging=False)


def test_battery_stereo_device():
    info = P.parse_battery(bytes([1, 0x06, 0x50]))
    assert info["stereo"].level == 0x50


def test_parser_accepts_push_header():
    # live ANC push from the buds (55 20 00 header, earbud gesture change)
    frame = bytes.fromhex("552000" "03e003" "00" "5b" "010500" "2350")
    parser = P.StreamParser()
    assert parser.feed(frame) == [(int(P.Push.ANC), bytes([0x01, 0x05, 0x00]))]


def test_anc_and_misc_parsers():
    # push shape: [enabled, wire, 0x00]
    assert P.parse_anc(bytes([1, D.ANC_NC_MID, 0])) == D.ANC_NC_MID
    # read-reply shape (live 0x401E payloads): the mode is payload[4], while
    # payload[1] stays 0x01 for every mode
    assert P.parse_anc(bytes.fromhex("020100010100")) == D.ANC_NC_HIGH
    assert P.parse_anc(bytes.fromhex("020100010500")) == D.ANC_OFF
    assert P.parse_anc(bytes.fromhex("020100010700")) == D.ANC_TRANSPARENCY
    assert P.parse_preset(bytes([D.PRESET_CUSTOM, 0])) == D.PRESET_CUSTOM
    assert P.parse_bass(bytes([1, 4])) == (True, 4)  # wire level; client converts to stop
    assert P.parse_bass(bytes([0, 0])) == (False, 0)
    assert P.parse_latency(bytes([1, 0])) is True
    assert P.parse_latency(bytes([2, 0])) is False
    assert P.parse_firmware(b"1.2.3.45") == "1.2.3.45"
    assert P.build_time_set(1700000000) == struct.pack(">I", 1700000000)


def test_ring_frame_matches_ear_web():
    # ear-web ringBuds(): send(61442 = 0xF002, [left=0x02, on=0x01])
    frame = P.build_frame(P.Cmd.RING_SET, P.build_ring_set(D.DEVICE_LEFT, True), seq=12)
    assert frame[:8] == bytes.fromhex("556001 02f0 02 00 0c".replace(" ", ""))
    assert frame[8:10] == bytes([0x02, 0x01])
    assert P.build_ring_set(D.DEVICE_RIGHT, False) == bytes([0x03, 0x00])


def test_battery_request_and_reply():
    # BudsLink BATTERY_GET (0xC007); B185 ignores ear-web's 0xBFC7
    assert int(P.Cmd.BATTERY_READ) == 0xC007
    frame = P.build_frame(P.Cmd.BATTERY_READ, b"", 1)
    assert frame[3:5] == bytes([0x07, 0xC0])
    # live 0x4007 reply payload: [count=2][left, 80%][right, 85%]
    info = P.parse_battery(bytes.fromhex("0202500355"))
    assert info["left"] == P.BatteryInfo(level=80, charging=False)
    assert info["right"] == P.BatteryInfo(level=85, charging=False)


def test_anc_wire_maps_are_inverses():
    for wire, (mode, strength) in D.ANC_WIRE_TO_MODE.items():
        assert D.ANC_MODE_TO_WIRE[(mode, strength)] == wire


def test_custom_eq_packet_layout_and_round_trip():
    packet = P.build_custom_eq_set({"bass": 3, "mid": -1, "treble": 0})
    assert len(packet) == 53
    assert packet[0] == 3  # band count
    total = struct.unpack_from("<f", packet, 1)[0]
    assert total == -3.0
    # band order: mid (PEAK), treble (HIGH_SHELF), bass (LOW_SHELF)
    mid_ftype = packet[5]
    mid_gain = struct.unpack_from("<f", packet, 6)[0]
    mid_freq = struct.unpack_from("<f", packet, 10)[0]
    assert (mid_ftype, mid_gain, mid_freq) == (D.FILTER_PEAK, -1.0, 980.0)
    treble_ftype = packet[18]
    treble_freq = struct.unpack_from("<f", packet, 23)[0]
    assert treble_ftype == D.FILTER_HIGH_SHELF
    assert treble_freq == 6900.0
    bass_ftype = packet[31]
    bass_freq = struct.unpack_from("<f", packet, 36)[0]
    assert bass_ftype == D.FILTER_LOW_SHELF
    assert bass_freq == 140.0
    # the SET packet uses band order [mid, treble, bass]; parse_custom_eq is
    # for READ responses which use [bass, mid, treble] (verified live)
    set_gains = {
        struct.unpack_from("<f", packet, off + 1)[0]
        for off in (5, 18, 31)
    }
    assert set_gains == {-1.0, 0.0, 3.0}


def test_gestures_parse():
    payload = bytes([2, 0x02, 1, 2, 9, 0x03, 1, 7, 1])
    rows = P.parse_gestures(payload)
    assert rows == [
        (0x02, 1, 2, 9),  # left, double tap, next track
        (0x03, 1, 7, 1),  # right, tap & hold, no action
    ]


# verbatim 0x4008 push captured live from the B185 (factory default gestures)
CAPTURED_GESTURES_PUSH = bytes.fromhex(
    "08"
    "02 01 02 02"  # left  double-tap -> play/pause
    "02 01 03 08"  # left  triple-tap  -> previous track
    "02 01 07 16"  # left  tap&hold    -> noise control (T+NC)
    "02 01 09 01"  # left  dbl-tap-hold-> no action
    "03 01 02 09"  # right double-tap -> next track
    "03 01 03 08"  # right triple-tap -> previous track
    "03 01 07 16"  # right tap&hold   -> noise control (T+NC)
    "03 01 09 01"  # right dbl-hold   -> no action
    "0a".replace(" ", "")
)


def test_gestures_from_real_capture():
    rows = P.parse_gestures(CAPTURED_GESTURES_PUSH)
    assert len(rows) == 8
    assert D.ACTION_BY_CODE[rows[0][3]] == "play_pause"
    assert D.ACTION_BY_CODE[rows[1][3]] == "prev_track"
    assert D.ACTION_BY_CODE[rows[2][3]] == "anc_cycle"  # 0x16 = T+NC variant
    assert D.ACTION_BY_CODE[rows[3][3]] == "none"
    assert D.ACTION_BY_CODE[rows[4][3]] == "next_track"
    assert D.ANC_SELECTOR_ACTIONS[rows[2][3]] == ("ANC CYCLE (T + NC)", (1, 1, 0))


def test_gesture_ui_labels_cover_actions():
    # every wire action needs a combo label (and vice versa)
    assert set(D.ACTION_UI_LABELS) == set(D.GESTURE_ACTIONS)


def test_bass_wire_conversion():
    # three-stage table verified live on B185: wire levels 0 / 5 / 10
    assert D.bass_wire_level(0) == 0
    assert D.bass_wire_level(1) == 5
    assert D.bass_wire_level(2) == 10
    assert D.bass_stop(10) == 2
    assert D.bass_stop(5) == 1
    assert D.bass_stop(0) == 0
