# Product

<!-- impeccable:product-schema 1 -->

## Platform

android

## Users

Security enthusiasts and hardware tinkerers who want to repurpose CMF Buds 2A earbuds as a covert audio relay — one bud as a remote microphone, the other as a live receiver. The user builds from source, understands Bluetooth, and treats the app as a personal field tool.

## Product Purpose

CMF Bud Relay turns a $35 pair of consumer earbuds into a remote listening device by exploiting the open RFCOMM trust model. It connects via the reversed proprietary protocol, provides full earbud control (battery, ANC, EQ, low latency), and routes SCO microphone audio from one bud through the phone to the other bud over A2DP. The app is both a proof-of-concept for Bluetooth security research and a functional field tool.

## Positioning

The only Android app that combines a full CMF/Nothing protocol implementation with a live SCO-to-A2DP audio relay pipeline — no firmware modification, no root, no exploit. Everything runs on stock Android APIs and the earbuds' own trust model.

## Operating Context

Used on a personal Android phone paired with CMF Buds 2A. The transmitter bud is placed in a room; the user walks away wearing the receiver bud and monitors live audio through the phone relay. Operates as a foreground service with persistent notification. Connection range is 10-30m per bud.

## Capabilities and Constraints

- Bluetooth Classic RFCOMM connection to CMF/Nothing earbuds (SPP UUID aeac4a03-dff5-498f-843a-34487cf133eb)
- Battery read (left, right, case with charging status)
- ANC mode control (Off, Transparency, NC Low/Mid/High, Adaptive)
- Low latency toggle
- Bud role assignment (transmitter/receiver, swappable)
- SCO audio capture at 8/16kHz mono, relayed to A2DP playback
- Volume control (0-200%) and relay stats (SCO state, buffer level, dropped frames)
- Foreground service for background operation
- SCO codec limits audio to phone-call quality (~64kbps)
- Total relay latency ~150-300ms

## Evidence on Hand

- Working APK (CMFBudRelay-v0.1.0-debug.apk) in project root
- Full protocol documentation in blog/index.html
- Community protocol references (petabyt/nothing, cmf_buds_control) in reference/

## Product Principles

1. Zero firmware modification — everything works through standard Android APIs and the existing trust model
2. Transparency over stealth — the app is a research tool, not malware; it shows what it's doing
3. Field-ready — the UI must be operable quickly and in low-light conditions
