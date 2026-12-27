---
name: CMF Bud Relay
description: Tactical field interface for covert earbud audio relay
colors:
  navy-black: "#0B0F19"
  dark-navy: "#131A2B"
  navy-surface: "#1A2236"
  slate-outline: "#263045"
  amber: "#D4A023"
  amber-dim: "#6B5012"
  cyan: "#22D3EE"
  cyan-dim: "#0E7490"
  signal-red: "#F87171"
  signal-green: "#10B981"
  text-primary: "#E2E8F0"
  text-secondary: "#8294A7"
typography:
  display:
    fontFamily: "Share Tech, sans-serif"
    fontWeight: 400
    letterSpacing: "3sp"
  title:
    fontFamily: "Share Tech, sans-serif"
    fontWeight: 400
    letterSpacing: "2sp"
  body:
    fontFamily: "Roboto, sans-serif"
    fontWeight: 400
  label:
    fontFamily: "Roboto, sans-serif"
    fontWeight: 500
    fontSize: "11sp"
    letterSpacing: "1sp"
rounded:
  chip: "6dp"
  button: "8dp"
  node: "circle"
spacing:
  section-h: "20dp"
  section-v: "14dp"
  hub-h: "16dp"
  chip-gap: "6dp"
components:
  relay-button:
    backgroundColor: "{colors.amber}"
    textColor: "{colors.navy-black}"
    rounded: "{rounded.button}"
    height: "52dp"
    padding: "0dp"
  relay-button-active:
    backgroundColor: "{colors.signal-red}"
    textColor: "{colors.navy-black}"
  anc-chip:
    backgroundColor: "transparent"
    textColor: "{colors.text-secondary}"
    rounded: "{rounded.chip}"
    height: "48dp"
  anc-chip-selected:
    backgroundColor: "rgba(212,160,35,0.15)"
    textColor: "{colors.amber}"
  bud-node:
    backgroundColor: "{colors.dark-navy}"
    textColor: "{colors.text-primary}"
    rounded: "{rounded.node}"
    size: "84dp"
  device-row:
    backgroundColor: "{colors.navy-surface}"
    textColor: "{colors.text-primary}"
    rounded: "{rounded.button}"
    padding: "16dp 14dp"
---

# Design System: CMF Bud Relay

## Overview

**Creative North Star: "The Field Console"**

A tactical single-screen interface for a covert audio relay tool, built for quick operation in low-light field conditions. The design earns its intelligence-aesthetic through genuine information density and signal-path clarity: every element serves an operational purpose, and the signature signal-path diagram makes the relay pipeline legible at a glance.

The visual language is dark, dense, and monochrome-anchored, with two chromatic signals -- amber for active/classified state and electric cyan for data flow -- cutting through a layered navy ground. Typography runs in two registers: Share Tech (a geometric sans from Google Fonts) for display, titles, and role labels; Roboto (platform default) for body text and secondary information. The result reads as purpose-built instrumentation, not consumer polish.

**Key Characteristics:**
- Single-screen, zero-scroll layout with edge-to-edge dark field
- Signal-path diagram as the central visual metaphor (L bud -- relay -- R bud)
- Amber/cyan dual-accent on a three-tone navy ground
- Tracked uppercase lettering throughout the interface
- 48dp minimum touch targets for field operability

## Colors

A constrained dark palette with two chromatic accents and a three-step navy depth scale.

### Primary

- **Amber** (#D4A023): Active state, primary actions, selected controls, charging indicators, and the relay activation button. The dominant accent; used sparingly but consistently for anything the operator should act on.
- **Amber Dim** (#6B5012): Selected chip background tint. The darkened amber used at 15% opacity for chip fill.

### Secondary

- **Electric Cyan** (#22D3EE): Signal flow, data path, receiver role, and relay glow. Applied to the signal-line animation dots, the RX bud border, and the relay node when active.
- **Cyan Dim** (#0E7490): Reserved as the secondary container tone in the Material 3 color scheme.

### Signal

- **Signal Red** (#F87171): Error, danger, low battery (at or below 15%), and disconnected state indicators.
- **Signal Green** (#10B981): Connected/linked status dot.

### Neutral

- **Navy Black** (#0B0F19): Primary background and canvas. The deepest tone.
- **Dark Navy** (#131A2B): Elevated surface cards (bud node interiors, switch track).
- **Navy Surface** (#1A2236): Secondary surface (device rows, surface variant).
- **Slate Outline** (#263045): Borders, dividers, inactive signal lines. The lightest structural tone.
- **Text Primary** (#E2E8F0): Body text and primary data values on the navy ground.
- **Text Secondary** (#8294A7): Labels, section headers, and secondary metadata. Maintains 5:1+ contrast against Navy Black.

### Named Rules

**The Two-Accent Rule.** Amber means "act" (connect, activate, selected). Cyan means "flowing" (signal path, data, receiver). No other chromatic accent enters the palette; status colors (red, green) are reserved for boolean state indicators and never used for interactive affordances.

**The Depth-Not-Shadow Rule.** Visual hierarchy comes from the three navy tones (Navy Black, Dark Navy, Navy Surface) rather than elevation shadows. Every container sits in one of three tonal lanes; no drop shadows exist in the system.

## Typography

**Display Font:** Share Tech (Google Fonts, geometric sans), weight 400. A monospaced-feeling display face with uniform stroke width and open apertures that reads as technical instrumentation. Applied across all display, headline, and title roles in the Material 3 type scale.

**Body Font:** Roboto (Android platform default), weight 400-500. Used for body text, secondary labels, and data values where legibility at small sizes matters more than character.

### Hierarchy

- **App Title** (Share Tech, 15sp, weight 400, 3sp tracking): "CMF BUD RELAY" header. Amber on Navy Black.
- **Section Header** (Share Tech, 11sp, weight 400, 2sp tracking): "NOISE CONTROL", "LOW LATENCY", "VOLUME", "PAIRED DEVICES". Text Secondary color.
- **Role Label** (Share Tech, 14sp, weight 400, 2sp tracking): "TX", "RX" beneath bud nodes. Role-colored (amber for TX, cyan for RX).
- **Relay Button** (Share Tech, 15sp, weight 400, 2sp tracking): "ACTIVATE RELAY" / "TERMINATE RELAY". Navy Black on amber/red fill.
- **Data Value** (Roboto, 24sp, weight bold): Battery percentage inside bud nodes.
- **Body Text** (Roboto, 12-14sp, weight 400-500): Device names, firmware versions, instructional text.
- **Micro Label** (Roboto, 9-11sp, weight bold, 1-1.5sp tracking): Telemetry labels ("SCO", "BUFFER", "DROPPED"), status badges ("LINKED", "STANDBY"), action labels ("CONNECT", "END", "SCAN").

### Named Rules

**The All-Caps Rule.** Every text element in the interface uses uppercase presentation. Share Tech text is set in uppercase strings directly; body-level text follows the same convention for labels and values. Sentence case appears only in the standby instructional line ("Pair CMF or Nothing earbuds via system settings").

## Layout

Single-activity, single-screen Android layout in Jetpack Compose. No navigation, no scrolling.

- **Edge-to-edge:** `enableEdgeToEdge()` with transparent status and navigation bars. Content padded by `WindowInsets.systemBars`.
- **Horizontal rhythm:** 20dp for section panels (StatusHeader, NoiseControlPanel, RelayPanel, DeviceList), 16dp for the signal hub and standby HUD.
- **Vertical rhythm:** 14dp vertical padding for status header and noise control, 16dp for relay panel and signal hub.
- **Signal hub:** Fills remaining vertical space via `weight(1f)`. Bud nodes and relay node arranged in a horizontal `Row` with signal lines filling weighted space between them.
- **Dividers:** 0.5dp `HorizontalDivider` in Slate Outline between major sections (header, hub, noise control, relay panel).

## Elevation & Depth

Flat. No drop shadows anywhere in the system. Depth is established entirely through tonal layering of the three navy values:

- **Ground plane:** Navy Black (#0B0F19) -- the app canvas and relay node interior.
- **Elevated surface:** Dark Navy (#131A2B) -- bud node circle interiors.
- **Raised surface:** Navy Surface (#1A2236) -- device list rows.

Borders in Slate Outline (#263045) at 1-2dp reinforce container boundaries without shadow. The relay node uses a 48dp cyan glow (animated opacity 0.15-0.4) as the sole luminous depth cue, reserved for active relay state.

## Shapes

- **Bud nodes:** 84dp circles with 2dp role-colored border (amber for TX, cyan for RX). Interior filled with Dark Navy.
- **Relay node:** 36dp circle with 1.5dp border. Border color shifts: Slate Outline (idle), Amber (SCO connected), Cyan (relay active).
- **Status dot:** 6dp circle (connection indicator, scanning pulse).
- **ANC chips:** 6dp rounded rectangle, 48dp height, 1dp border. Six chips in an evenly weighted row with 6dp gap.
- **Relay button:** 8dp rounded rectangle, 52dp height, full width.
- **Device rows:** 8dp rounded rectangle with 16dp horizontal / 14dp vertical padding.

## Components

### Signal Hub (Signature Component)

The central visual metaphor. A horizontal pipeline: L bud circle, signal line, relay node, signal line, R bud circle. When relay is active, three cyan dots flow along each signal line at 1800ms linear cycle, the relay node border turns cyan with a pulsing glow (1000ms EaseInOut), and bud borders go full opacity. When inactive, signal lines render in Slate Outline, borders dim to 50% opacity. A "SWAP ROLES" text button sits below the pipeline. Case battery and firmware version appear beneath.

### Standby HUD

Replaces the connected signal hub when no devices are paired. Shows the same L-node/relay/R-node pipeline structure but entirely in dimmed Slate Outline (40% opacity borders, 30% opacity signal lines). A pulsing amber "SCANNING" indicator (2000ms EaseInOut, 30-80% opacity) and instructional text sit below the skeleton. A telemetry row (BT/SCO/RELAY) in Text Secondary anchors the bottom.

### Bud Node

84dp circle displaying battery percentage (24sp bold), side label ("L"/"R", 11sp), and role label beneath ("TX"/"RX" in Share Tech 14sp, role-colored). Charging state shown as "CHG" (9sp amber) below the role. Border color encodes role: amber for transmitter, cyan for receiver.

### Relay Button

Full-width, 52dp, 8dp rounded. Two states: "ACTIVATE RELAY" (amber fill, navy text) and "TERMINATE RELAY" (red fill, navy text). Share Tech 15sp with 2sp tracking.

### ANC Chip Row

Six equally weighted chips at 48dp height with 6dp rounded corners. Selected chip: amber border, 15% amber background tint, amber bold text. Unselected: slate outline border, transparent background, Text Secondary text.

### Connection Indicator

6dp status dot with text label. Connected: Signal Green dot (pulsing 40-100% opacity at 1200ms EaseInOut) + "LINKED". Disconnected: Signal Red dot (steady) + "STANDBY". Accompanied by a text button ("END" or "SCAN").

### Device Row

Navy Surface card with 8dp rounded corners. Amber status dot (8dp, 60% opacity), device name (14sp medium), MAC address (11sp Text Secondary), and "CONNECT" label (11sp bold amber).

### Telemetry Row

Three evenly spaced items, each with a micro label (9sp bold, 1.5sp tracking, Text Secondary) above a value (14sp bold, color-coded: green for active, red for down, cyan for data, amber for warnings).

### Volume Slider

Material 3 Slider with amber thumb and active track, Slate Outline inactive track. "VOLUME" label in Share Tech left-aligned, percentage value right-aligned. Appears only when relay is active, with fadeIn + slideInVertically animation.

## Do's and Don'ts

### Do:

- **Do** use amber (#D4A023) exclusively for actionable and active-state elements, never for passive decoration.
- **Do** use cyan (#22D3EE) exclusively for signal flow and receiver-role indicators.
- **Do** set all labels and headers in tracked uppercase (1-3sp letter-spacing).
- **Do** maintain 48dp minimum height for touch targets (ANC chips, buttons).
- **Do** use the three-tone navy depth scale (Navy Black, Dark Navy, Navy Surface) instead of shadows.
- **Do** reserve Share Tech for display, title, section headers, and role labels; use Roboto for body text and data values.

### Don't:

- **Don't** introduce drop shadows or elevation. Depth comes from tonal layering only.
- **Don't** add a third chromatic accent beyond amber and cyan. Status reds and greens are boolean indicators, not accents.
- **Don't** use sentence-case or mixed-case for labels; the system is all-caps except for the standby instructional line.
- **Don't** place navigation elements or secondary screens; the interface is a single-screen console.
- **Don't** use icon glyphs or emoji; all indicators are text labels ("TX", "RX", "CHG", "RLY", "OFF") and geometric shapes (circles, lines).
