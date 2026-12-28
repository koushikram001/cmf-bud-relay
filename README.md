# CMF Eavesdrop

**Turn your earbuds into a spy mic with one tap.**

CMF Eavesdrop is an Android app that exploits the Bluetooth SCO (microphone) and A2DP (audio playback) profiles on CMF/Nothing earbuds to create a live eavesdropping device. One earbud captures ambient sound via its microphone, the phone bridges the audio stream, and the other earbud plays it back in real time.

<p align="center">
  <img src=".github/screenshots/standby.png" width="250" alt="Standby HUD" />
  <img src=".github/screenshots/connected.png" width="250" alt="Connected State" />
  <img src=".github/screenshots/active.png" width="250" alt="Eavesdrop Active" />
</p>

<a href="https://www.producthunt.com/products/cmf-bud-relay?embed=true&amp;utm_source=badge-featured&amp;utm_medium=badge&amp;utm_campaign=badge-cmf-bud-relay" target="_blank" rel="noopener noreferrer"><img alt="cmf-bud-relay - Eavesdrop through consumer earbuds. Open source. | Product Hunt" width="250" height="54" src="https://api.producthunt.com/widgets/embed-image/v1/featured.svg?post_id=1386084&amp;theme=light&amp;t=1798454541116"></a>

## Features

- **Live Eavesdrop** - SCO-to-A2DP bridge captures mic input from one bud and streams it to the other
- **Role Assignment** - Assign transmitter (MIC) and receiver (SPK) roles to left/right buds, swap with one tap
- **ANC Control** - Full noise control: Off, Transparency, Low/Mid/High NC, Adaptive
- **Low Latency Mode** - Toggle low-latency audio for minimal delay
- **Volume Control** - Independent relay volume (0-200%)
- **Live Telemetry** - Real-time SCO status, buffer level, and dropped frame monitoring
- **Battery Monitoring** - Per-bud and case battery with charging indicators

## UI Design

Tactical field-tool aesthetic with a navy-black ground, amber/cyan accent system, and a signature signal-path visualization:

| Element | Purpose |
|---|---|
| Signal Hub | L/R bud circles connected through relay node with animated signal-flow dots |
| Standby HUD | Dimmed signal skeleton with pulsing scan indicator and system telemetry |
| Share Tech | Geometric display typeface for tactical UI voice |
| Color System | Amber = action/classified, Cyan = signal/data, Red = stop, Green = status |

## Requirements

- Android 10+ (API 29)
- CMF Buds 2A or Nothing earbuds (paired via system Bluetooth settings)
- Bluetooth and Microphone permissions

## Build

```bash
git clone https://github.com/koushikram001/cmf-bud-relay.git
cd cmf-bud-relay
./gradlew assembleDebug
adb install app/build/outputs/apk/debug/app-debug.apk
```

## How It Works

1. **Pair** your CMF/Nothing earbuds via Android Bluetooth settings
2. **Connect** to the buds through the app
3. **Assign roles** - TX (transmitter/mic) and RX (receiver/speaker)
4. **Start Eavesdrop** - the app opens an SCO channel for mic capture and relays audio over A2DP
5. **Monitor** - watch SCO status, buffer levels, and dropped frames in real time

## Protocol

The app communicates with CMF Buds 2A over Bluetooth Classic RFCOMM using the SPP UUID `aeac4a03-dff5-498f-843a-34487cf133eb`. Commands are sent as binary packets with a custom protocol for ANC control, low-latency toggle, and device state queries.

## Tech Stack

- Kotlin + Jetpack Compose
- Material 3 with custom dark color scheme
- Bluetooth Classic (RFCOMM/SPP)
- SCO audio capture + AudioTrack playback
- Foreground service for background relay

## Disclaimer

This project is for **educational and authorized security research purposes only**. Only use this tool on devices you own or have explicit permission to test. Unauthorized interception of communications is illegal in most jurisdictions.

## License

MIT
