"""Interactive debug / verification harness.

Run:  uv run python -m cmf_buds --list        (enumerate paired CMF devices)
      uv run python -m cmf_buds --debug       (connect + live TX/RX console)
"""

from __future__ import annotations

import asyncio
import logging
import sys

from . import device as D
from .manager import DeviceManager
from .transport import list_paired_devices


def parse_address(text: str | None) -> int | None:
    if not text:
        return None
    cleaned = text.strip().replace("-", ":").replace(" ", "")
    try:
        return int(cleaned.replace(":", ""), 16)
    except ValueError:
        print(f"bad address: {text!r}")
        return None


async def run_list() -> None:
    devices = await list_paired_devices()
    if not devices:
        print("No paired CMF / Nothing devices found.")
        print("Pair the buds in Windows settings, then take them out of the case.")
        return
    print("Paired CMF / Nothing devices:")
    for device in devices:
        state = "connected" if device.is_connected else "not connected"
        print(f"  {device.name!r}  addr={device.address:012X}  [{state}]  id={device.id}")


_HELP = """commands:
  anc off|transparency|low|mid|high|adaptive
  eq dirac|pop|rock|classical|electronic|vocals|custom
  bass 0|1|2            low latency on|off
  custeq <bass> <mid> <treble>   (-6..+6 dB each)
  ring l|r|off          gestures
  gestset <l|r> <gesture> <action>   e.g. gestset r double_tap next_track
  state                 battery
  fw                    help
  quit
"""


async def run_debug(address: int | None, name_hint: str | None) -> None:
    logging.basicConfig(
        level=logging.DEBUG,
        format="[log] %(name)s: %(message)s",
        stream=sys.stdout,
    )
    manager = DeviceManager(address=address, name_hint=name_hint)
    manager.on_status = lambda s, d: print(f"[status] {s} {d}", flush=True)
    manager.on_raw = lambda d, hx: print(f"[{d}] {hx}", flush=True)

    def on_state(key, value):
        print(f"[state] {key} = {value}", flush=True)

    manager.on_state = on_state
    manager.start(auto_connect=True)

    loop = asyncio.get_running_loop()
    print(_HELP)
    try:
        while True:
            line = await loop.run_in_executor(None, input, "cmf> ")
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            cmd, args = parts[0].lower(), parts[1:]
            if cmd in ("q", "quit", "exit"):
                break
            if not manager.client:
                print("(not connected)")
                continue
            try:
                if cmd == "anc":
                    mode, strength = _anc_args(args[0] if args else "off")
                    manager.submit(manager.client.set_anc(mode, strength))
                elif cmd == "eq":
                    manager.submit(manager.client.set_preset(args[0].lower()))
                elif cmd == "bass":
                    manager.submit(manager.client.set_bass(int(args[0])))
                elif cmd == "custeq" and len(args) == 3:
                    gains = {"bass": int(args[0]), "mid": int(args[1]), "treble": int(args[2])}
                    manager.submit(manager.client.set_custom_eq(gains))
                elif cmd == "latency":
                    manager.submit(manager.client.set_low_latency(args[0].lower() == "on"))
                elif cmd == "ring":
                    side = {"l": "left", "r": "right"}.get(args[0].lower(), args[0].lower())
                    if side == "off":
                        manager.submit(manager.client.ring("left", False))
                        manager.submit(manager.client.ring("right", False))
                    else:
                        manager.submit(manager.client.ring(side, True))
                elif cmd == "battery":
                    manager.submit(manager.client.read_battery())
                elif cmd == "state":
                    for key, value in manager.state.items():
                        print(f"  {key} = {value}")
                elif cmd == "fw":
                    print(" ", manager.state.get("firmware"))
                elif cmd == "gestures":
                    for row in (manager.state.get("gestures") or []):
                        print("  ", row)
                elif cmd == "gestset" and len(args) == 3:
                    side = {"l": "left", "r": "right"}.get(args[0].lower(), args[0].lower())
                    manager.submit(manager.client.set_gesture(side, args[1].lower(), args[2].lower()))
                else:
                    print(_HELP)
            except Exception as exc:
                print(f"error: {exc!r}")
    finally:
        manager.shutdown()


def _anc_args(value: str) -> tuple[str, str | None]:
    v = value.lower()
    if v in ("off", "0"):
        return "off", None
    if v in ("transparency", "trans", "t"):
        return "transparency", None
    if v in D.ANC_STRENGTHS:
        return "nc", v
    if v in ("nc", "on", "1"):
        return "nc", "mid"
    raise ValueError(f"unknown anc mode {v!r}")


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(prog="cmf_buds", description="CMF Buds 2a desktop controller")
    parser.add_argument("--list", action="store_true", help="list paired CMF/Nothing devices")
    parser.add_argument("--debug", action="store_true", help="console harness with live TX/RX")
    parser.add_argument("--device", help="bluetooth address AA:BB:CC:DD:EE:FF")
    parser.add_argument("--name", help="device name hint")
    args = parser.parse_args(argv)

    address = parse_address(args.device)
    if args.list:
        asyncio.run(run_list())
        return
    if args.debug:
        asyncio.run(run_debug(address, args.name))
        return
    from .ui.app import run_app

    run_app()


if __name__ == "__main__":
    main(sys.argv[1:])
