"""CMF Buds 2a (model B185) capability table and wire-value constants.

Values verified against the reverse-engineered device configuration in
radiance-project/ear-web (res/js/ear_config_file.json + MainControl_hoothoot).
"""

from __future__ import annotations

import uuid

MODEL_CODE = "B185"
MODEL_NAMES = ("CMF Buds 2a", "CMF BUDS 2A", "CMF Buds 2")

# Nothing / CMF expose their control channel over Bluetooth Classic SPP.
SPP_SERVICE_UUID = uuid.UUID("aeac4a03-dff5-498f-843a-34487cf133eb")

# --------------------------------------------------------------------------
# ANC
# --------------------------------------------------------------------------
# Wire byte -> meaning (ear-web readANC / setANC_BT):
#   0x05 = Off, 0x07 = Transparency,
#   0x03 = NC Low, 0x02 = NC Mid, 0x01 = NC High, 0x04 = NC Adaptive

ANC_OFF = 0x05
ANC_TRANSPARENCY = 0x07
ANC_NC_LOW = 0x03
ANC_NC_MID = 0x02
ANC_NC_HIGH = 0x01
ANC_NC_ADAPTIVE = 0x04

ANC_WIRE_TO_MODE: dict[int, tuple[str, str | None]] = {
    ANC_OFF: ("off", None),
    ANC_TRANSPARENCY: ("transparency", None),
    ANC_NC_LOW: ("nc", "low"),
    ANC_NC_MID: ("nc", "mid"),
    ANC_NC_HIGH: ("nc", "high"),
    ANC_NC_ADAPTIVE: ("nc", "adaptive"),
}

ANC_MODE_TO_WIRE: dict[tuple[str, str | None], int] = {
    ("off", None): ANC_OFF,
    ("transparency", None): ANC_TRANSPARENCY,
    ("nc", "low"): ANC_NC_LOW,
    ("nc", "mid"): ANC_NC_MID,
    ("nc", "high"): ANC_NC_HIGH,
    ("nc", "adaptive"): ANC_NC_ADAPTIVE,
}

ANC_STRENGTHS = ("low", "mid", "high", "adaptive")


# --------------------------------------------------------------------------
# EQ presets ("listening mode" on 2-series models)
# --------------------------------------------------------------------------
# Preset codes from MainControl_hoothoot EQButtonPress calls. Code 0 and 7
# both resolve to the Dirac tuning on this model.

PRESET_DIRAC = 7
PRESET_POP = 3
PRESET_ROCK = 1
PRESET_CLASSICAL = 5
PRESET_ELECTRONIC = 2
PRESET_VOCALS = 4
PRESET_CUSTOM = 6

PRESETS: dict[str, int] = {
    "dirac": PRESET_DIRAC,
    "pop": PRESET_POP,
    "rock": PRESET_ROCK,
    "classical": PRESET_CLASSICAL,
    "electronic": PRESET_ELECTRONIC,
    "vocals": PRESET_VOCALS,
    "custom": PRESET_CUSTOM,
}

PRESET_ALIASES = {0: "dirac", 7: "dirac", 3: "pop", 1: "rock", 5: "classical", 2: "electronic", 4: "vocals", 6: "custom"}

PRESET_ORDER = ("dirac", "pop", "rock", "classical", "electronic", "vocals", "custom")


# --------------------------------------------------------------------------
# Custom EQ (3-band, +-6 dB)
# --------------------------------------------------------------------------
# name -> (center_freq_hz, q, filter_type). filter types: 0 low-shelf,
# 1 peak, 2 high-shelf. Band wire order is mid, treble, bass (see protocol).

FILTER_LOW_SHELF = 0
FILTER_PEAK = 1
FILTER_HIGH_SHELF = 2

EQ_BANDS: dict[str, tuple[int, float, int]] = {
    "bass": (140, 0.8, FILTER_LOW_SHELF),
    "mid": (980, 0.7, FILTER_PEAK),
    "treble": (6900, 1.0, FILTER_HIGH_SHELF),
}

EQ_MIN_DB = -6
EQ_MAX_DB = 6


# --------------------------------------------------------------------------
# Ultra Bass
# --------------------------------------------------------------------------
# Three UI stops; wire levels verified live on B185: 0 / 5 / 10
# (ear-web's BASS_LEVEL_WIRE_B189 table; the 2a uses it too despite not
# being listed in ear-web's usesThreeStageBass()).

BASS_LEVELS = (0, 1, 2)
BASS_WIRE = (0, 5, 10)


def bass_wire_level(stop: int) -> int:
    stop = max(0, min(2, int(stop)))
    return BASS_WIRE[stop]


def bass_stop(wire_level: int) -> int:
    try:
        return BASS_WIRE.index(wire_level)
    except ValueError:
        return 0


# --------------------------------------------------------------------------
# Find my buds
# --------------------------------------------------------------------------

DEVICE_LEFT = 0x02
DEVICE_RIGHT = 0x03
RING_ON = 0x01
RING_OFF = 0x00


# --------------------------------------------------------------------------
# Gestures
# --------------------------------------------------------------------------

GESTURE_TYPES: dict[str, int] = {
    "double_tap": 2,
    "triple_tap": 3,
    "tap_hold": 7,
    "double_tap_hold": 9,
}

GESTURE_ACTIONS: dict[str, int] = {
    "none": 1,
    "play_pause": 2,
    "prev_track": 8,
    "next_track": 9,
    # Noise control = ANC cycle; 10/20/21/22 differ only in which modes the
    # hold gesture cycles through, as [transparency, nc, off] flags:
    #   10=[1,1,1] all three   20=[0,1,1] nc+off
    #   21=[1,0,1] t+off       22=[1,1,0] t+nc  (B185 default)
    "anc_cycle": 10,
    "voice_assistant": 11,
    "volume_up": 18,
    "volume_down": 19,
}

# wire action -> (label, [transparency, nc, off]) for Noise-control actions
ANC_SELECTOR_ACTIONS: dict[int, tuple[str, tuple[int, int, int]]] = {
    10: ("ANC CYCLE (ALL MODES)", (1, 1, 1)),
    20: ("ANC CYCLE (NC + OFF)", (0, 1, 1)),
    21: ("ANC CYCLE (T + OFF)", (1, 0, 1)),
    22: ("ANC CYCLE (T + NC)", (1, 1, 0)),
}

ACTION_LABELS: dict[str, str] = {
    "none": "NO ACTION",
    "play_pause": "PLAY / PAUSE",
    "prev_track": "PREVIOUS TRACK",
    "next_track": "NEXT TRACK",
    "anc_cycle": "ANC CYCLE",
    "voice_assistant": "VOICE ASSISTANT",
    "volume_up": "VOLUME UP",
    "volume_down": "VOLUME DOWN",
}

# Compact variants for the gesture combos (the full labels are tooltips).
ACTION_UI_LABELS: dict[str, str] = {
    "none": "NO ACTION",
    "play_pause": "PLAY / PAUSE",
    "prev_track": "PREV TRACK",
    "next_track": "NEXT TRACK",
    "anc_cycle": "ANC CYCLE",
    "voice_assistant": "VOICE",
    "volume_up": "VOL UP",
    "volume_down": "VOL DOWN",
}

GESTURE_LABELS: dict[str, str] = {
    "double_tap": "DOUBLE TAP",
    "triple_tap": "TRIPLE TAP",
    "tap_hold": "TAP & HOLD",
    "double_tap_hold": "DBL TAP & HOLD",
}

ACTION_BY_CODE = {code: name for name, code in GESTURE_ACTIONS.items()}
# every Noise-control variant resolves to the anc_cycle slot
ACTION_BY_CODE.update({code: "anc_cycle" for code in ANC_SELECTOR_ACTIONS})


# --------------------------------------------------------------------------
# Battery device ids
# --------------------------------------------------------------------------

BATTERY_IDS = {"left": 0x02, "right": 0x03, "case": 0x04, "stereo": 0x06}
