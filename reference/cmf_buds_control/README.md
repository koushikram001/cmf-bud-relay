# cmf-buds

A small, fast Windows desktop app for the **Nothing / CMF Buds 2a** — the
features Nothing X gives you on a phone, without the phone.

Nothing ships no desktop app, so this talks to the buds directly over their
Bluetooth SPP control channel using a protocol reverse-engineered from
[ear-web](https://github.com/radiance-project/ear-web) and cross-checked
against [something-x](https://github.com/SoaOaoS/something-x) and
[BudsLink](https://github.com/maniacx/BudsLink).

The UI follows Nothing's Teenage Engineering-inspired design language:
dot-matrix type, black/white/orange palette, pill buttons and module cards.

![ui preview](docs/ui_preview.png)

Gestures open as a sheet over the dashboard (no reflow, no scrollbar):

![gestures sheet](docs/ui_gestures.png)

## Features

- **Noise control** — off / transparency / noise cancellation, with NC strength
  (low / mid / high / adaptive) on this model
- **Equaliser** — Dirac, pop, rock, classical, electronic, vocals, plus a
  3-band custom EQ (bass / mid / treble, −6…+6 dB)
- **Ultra bass** — three-stage bass enhancement
- **Low latency** mode
- **Battery** — left / right / case levels and charging state (read on connect
  and polled)
- **Find my buds** — ring the left or right bud
- **Gestures** — read and edit the tap assignments for both buds
- **Firmware** version
- **System tray** — runs minimised, live state in the tray menu

## Requirements

- Windows 10/11, Bluetooth adapter
- The buds paired in Windows Settings (*they must be paired, not just visible*)
- [uv](https://docs.astral.sh/uv/) (or any Python 3.13 environment with the
  dependencies from `pyproject.toml`)

Python **3.13** is pinned in `.python-version` because the `winrt-*` projection
wheels used here have no 3.14 builds yet.

## Quick start

```powershell
uv sync
uv run python -m cmf_buds
```

The app finds the paired buds automatically, connects, reads the current state
and stays in sync. Closing the window keeps it in the tray; quit from the tray
menu (or the ✕ in the title bar with *Quit*).

### Command-line diagnostics

```powershell
uv run python -m cmf_buds --list    # list paired CMF/Nothing devices
uv run python -m cmf_buds --debug   # interactive protocol console
```

The GUI has no console, so it always writes a debug log to
`%LOCALAPPDATA%\CMFBuds\cmf_buds.log` (raw TX/RX included). Open it from the
tray menu → **Open log**.

`--debug` commands:

| command | meaning |
| --- | --- |
| `anc off\|transparency\|low\|mid\|high\|adaptive` | set noise control |
| `eq dirac\|pop\|rock\|classical\|electronic\|vocals\|custom` | listening mode |
| `bass 0\|1\|2` | ultra-bass stage |
| `custeq <bass> <mid> <treble>` | custom EQ gains (−6…+6) |
| `latency on\|off` | low-latency audio |
| `ring l\|r\|off` | ring a bud |
| `gestset <l\|r> <gesture> <action>` | write a gesture (e.g. `gestset r double_tap next_track`) |
| `gestures` | print decoded gesture rows |
| `state` | print the cached device state |
| `battery` | ask the buds for battery state |
| `fw` | print the firmware version |
| `quit` | disconnect and exit |

## How it works

**Transport.** The buds expose a custom RFCOMM service
(`aeac4a03-dff5-498f-843a-34487cf133eb`) for control. The app opens it with the
Windows Runtime (`StreamSocket`) through the `winrt-*` Python projections. A
`pyserial` transport is included as a fallback for machines where Windows
exposes the SPP service as a COM port (the buds' control service is *not* the
standard SPP UUID, so this only works if such a port exists for your unit).

**Framing.** Every message is
`55 60 01 | cmd_lo cmd_hi | len | 00 | seq | payload | crc_lo crc_hi`.
Requests carry a CRC-16/MODBUS (init `0xFFFF`, poly `0xA001`); the buds echo
our sequence number in their replies.

**Replies are not CRC-checked.** The buds' reply CRC is not CRC-16/MODBUS (this
was brute-forced against live captures — no standard variant matches), and
ear-web itself never validates incoming frames. The parser therefore syncs on
the `0x55` byte, accepts both control pairs (`55 60 01` replies and `55 20 00`
unsolicited pushes, e.g. an ANC change made with the earbud gesture) and uses
the length byte for framing.

**State.** The app mirrors ear-web's init sequence: battery read, listening
mode, custom EQ, firmware, UTC time, latency, gestures, noise control, bass.
Pushes (`0x4050`, `0x4044`, `0x404E`, `0x4041`, `0x4042`, `0x4008`/`0x4018`,
`0x401E`/`0xE003`/`0x6003`, `0xE001`/`0x4007`) keep the UI live; a `0xE002`
device-status push is used as a cue to re-read the battery snapshot.

**Link drops after changes.** On firmware 1.0.1.60 the buds drop the RFCOMM
link shortly after an *effective* setting change (EQ, listening mode, ANC
mode, gesture). This looks like their audio stack restarting, and Windows
reports it as `ERROR_OPERATION_ABORTED` — the same signal Microsoft's own
RFCOMM sample treats as a remote hang-up. The manager auto-reconnects (5 s
cadence) and replays the init sequence, so the UI recovers on its own.

### Protocol notes (CMF Buds 2a / B185)

- Battery: read `0xC007` (BudsLink's `BATTERY_GET`); the B185 answers with
  `0x4007`, payload `[count][device_id, level]…` where ids are
  `2=left, 3=right, 4=case, 6=stereo` and bit 7 of the level byte means
  charging. ear-web's `0xBFC7` read is silently ignored on this model.
  The same payload also arrives as an unsolicited push (`0xE001`/`0x4007`).

- Noise control: `0xF00F`, payload `[0x01, wire, 0x00]`;
  wires `5=off, 7=transparency, 3=NC low, 2=NC mid, 1=NC high, 4=adaptive`.
  The `0x401E` read reply is `[0x02, 0x01, 0x00, enabled, wire, 0x00]` on
  this model (the wire is byte 4; byte 1 is a constant `0x01`), while ANC
  pushes (`0xE003`/`0x6003`) are `[enabled, wire, 0x00]`.
- Listening mode (preset): `0xF01D`, payload `[preset, 0x00]`;
  presets `0=dirac, 1=pop, 2=rock, 3=classical, 4=electronic, 5=vocals, 6=custom`.
- Custom EQ set: `0xF041`, packet `[count=3][total gain f32]
  [band×13 B][9 zero bytes]`, bands in **mid, treble, bass** order
  (`[filter][gain f32][freq f32][q f32]`), `total gain = -max(0, max gain)`.
  The read response (`0x4044`) uses **bass, mid, treble** order — verified
  live against the band centre frequencies (140 / 980 / 6900 Hz).
- Ultra bass: `0xF051`, payload `[enabled, wire]`; wires `0, 5, 10`.
- Low latency: `0xF040`, payload `[0x01|0x02, 0x00]`.
- Ring: `0xF002`, payload `[bud(2=left,3=right), on]` (`[bud,0]` to stop).
- Gestures: read `0xC018` → reply/push rows `[device, button, type, action]`;
  set `0xF043`, payload `[0x01, device, button, type, action]`.
  Types: `2=double, 3=triple, 7=tap-hold, 9=double-tap-hold`.
  Actions: `1=none, 2=play/pause, 8=prev, 9=next, 11=voice assistant,
  18/19=volume, 10/20/21/22=noise-control cycle variants`.

## Project layout

```
cmf_buds/
  protocol.py          framing, CRC, payload builders/parsers
  device.py            B185 constants: ANC/EQ/bass/gesture maps
  client.py            async session, state cache, init sequence, setters
  manager.py           background asyncio thread + auto-reconnect
  settings.py          persisted preferences
  transport/
    rfcomm_winrt.py    WinRT StreamSocket transport + device discovery
    serial_port.py     pyserial COM-port fallback
  ui/
    theme.py           palette, QSS, font loading
    widgets.py         pills, toggles, sliders, cards
    app.py             main window, tray, wiring
tests/test_protocol.py 20 tests, incl. byte-exact live captures
```

## Tests

```powershell
uv run pytest tests -q
```

## Known limitations

- The case level only appears when **both buds are docked in the open case**
  (same as Nothing X: the case has no independent Bluetooth link, the buds
  relay its level). With the buds out, the reply contains left/right only and
  the UI shows `--` for CASE. Docking them triggers a `0xE002` status push,
  which makes the app re-read the snapshot immediately.
- Ear-web lists the B185 as ANC variant `basic`; the extra NC strengths
  (low/mid) are exposed live on this unit and work, but adaptive behaviour is
  not characterised.
- Changing a setting may briefly drop the link (see above) — the app
  reconnects and resyncs automatically.

## Credits

- Protocol knowledge: [radiance-project/ear-web](https://github.com/radiance-project/ear-web)
  (AGPL-3.0) — the primary reference; [SoaOaoS/something-x](https://github.com/SoaOaoS/something-x)
  (MIT) and [maniacx/BudsLink](https://github.com/maniacx/BudsLink) for
  cross-checking.
- Fonts: [Doto](https://fonts.google.com/specimen/Doto) and
  [Space Grotesk](https://fonts.google.com/specimen/Space+Grotesk), both under
  the SIL Open Font License (see `assets/fonts/`).

Because the protocol implementation is derived from ear-web, this project is
distributed under the **GNU Affero General Public License v3.0** — see
`LICENSE`.
