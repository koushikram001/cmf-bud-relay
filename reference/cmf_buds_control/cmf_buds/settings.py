"""Small JSON settings store in %APPDATA%/cmf_buds."""

from __future__ import annotations

import json
import os
from pathlib import Path

_DIR = Path(os.getenv("APPDATA") or Path.home()) / "cmf_buds"
_FILE = _DIR / "settings.json"

_DEFAULTS: dict = {
    "device_name": None,
    "device_address": None,
    "run_in_tray": True,
    "start_with_windows": False,
    "debug": False,
}


def load() -> dict:
    data = dict(_DEFAULTS)
    try:
        data.update(json.loads(_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return data


def save(data: dict) -> None:
    try:
        _DIR.mkdir(parents=True, exist_ok=True)
        _FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def path() -> Path:
    return _FILE
