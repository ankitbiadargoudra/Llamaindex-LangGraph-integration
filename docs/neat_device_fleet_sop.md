# Neat Device Fleet — Admin & Troubleshooting Reference

**Applies to:** Neat Bar Gen 2, Neat Bar Pro, Neat Board, Neat Board 50, Neat Board Pro, Neat Frame, Neat Pad
**Audience:** NOC Operators, UCC Operations, Platform Admins
**Source:** AV Device Intelligence Platform — Device Type Exploration, June 2026

## 1. Fleet Overview

Neat makes all-in-one video bars, boards, and controller pads for Microsoft Teams Rooms and Zoom Rooms. All Neat models in the Micron fleet share the same local HTTPS web admin API, authenticated with a JWT bearer token. Some models also expose the Neat Pulse cloud API for fleet-wide management.

| Model | What it is | Typical use |
|---|---|---|
| Neat Bar Gen 2 | Room video bar (camera + mic + speaker) | Default choice for small–medium Teams/Zoom rooms |
| Neat Bar Pro | Room video bar (3-screen, advanced speaker framing) | Medium–large rooms |
| Neat Board | All-in-one 55" interactive display | Replaces a TV + Bar setup |
| Neat Board 50 | All-in-one 50" interactive display | Huddle/small rooms |
| Neat Board Pro | All-in-one 65" interactive display | Flagship — largest rooms |
| Neat Frame | Personal-scale video device (32") | Desk / personal use |
| Neat Pad | Touchscreen scheduler and controller | Always paired with a Neat Bar |

## 2. Authentication

All Neat devices use **JWT bearer authentication** against the device's local HTTPS web admin API. There is no session-cookie or digest-auth variant in this fleet — if a Neat device fails to authenticate, first confirm the JWT token has not expired before escalating.

## 3. What Can Be Read and Written

For Bar, Bar Pro, Board, Board 50, Board Pro, and Frame:
- **Readable:** status, firmware version, network configuration, AV configuration (and touch state for Board models).
- **Writable:** NTP server, timezone, AV settings, certificates. Reboot is supported.
- **Firmware:** read + update supported via the API.

**Neat Pad is different and must be treated as its own device class.** It only supports:
- **Readable:** status, MAC address, IP address, firmware version.
- **Writable:** limited — Time and Language settings are **not** available via the Pad's own web admin API. Any Time/Language change must go through the paired Neat Bar instead.
- **Firmware:** read-only via the Pad API.

Do not reuse the Bar/Board write baseline for a Neat Pad. Its write scope is narrower and needs its own instruction document.

## 4. Safe vs. Risky Fields for Auto-Healing

This applies across the whole Neat fleet:

- **Safe to auto-heal:** NTP server, timezone, auto-wake schedule, display brightness, audio defaults.
- **Never auto-heal:** firmware version, primary platform mode (Teams/Zoom), hostname, network identity.
- **Always requires a human:** any device with no write API available, any device currently in an active call, or a fix that failed on retry.

## 5. Troubleshooting Playbook

### 5.1 Factory reset a Neat Bar
1. Confirm the device is not currently in an active call — never reset mid-call.
2. From the local web admin UI (or Neat Pulse if cloud-managed), navigate to Settings → Reset.
3. Select factory reset and confirm. The device will reboot automatically.
4. After reboot, re-provision network settings and NTP server to the Micron baseline (`ntp.micron.com`).
5. Verify the device re-registers with Neat Pulse (if applicable) and re-pairs with its Neat Pad, if one is present.

### 5.2 Poor video quality or no video output
1. Check the device's live status via the web admin API — confirm `status = online` and no active firmware update in progress.
2. Check camera exposure/framing settings under AV configuration.
3. If the issue persists, check network throughput to the device — Neat bars are sensitive to sustained packet loss during calls.
4. If no fix is found remotely, escalate to a ServiceNow ticket with the diagnostic bundle (device, room, symptom, timestamps).

### 5.3 NTP / clock drift
This is the most common auto-healable drift on Neat devices. If the live `ntp_server` value no longer matches the Micron baseline (`ntp.micron.com`), the self-healing agent will automatically correct it via `PUT /api/v1/mgmt/network/ntp` — no human action is required unless the automatic fix fails on retry, in which case it escalates.

### 5.4 Why can't this device be rebooted directly by the platform?
Every Neat model in this fleet **does** support reboot via the API — if a reboot request is being blocked, the most likely causes are: the device is in an active call (all write/control actions are held until the call ends), or the device has `no_write_capability` flagged in its instruction document (this should not apply to any listed Neat model, but always double-check the device's specific instruction record before assuming it's a bug).

## 6. Neat Pulse (Cloud Management)

Neat Pulse is the optional cloud fleet-management layer for Neat devices, used alongside — not instead of — the local device API. If direct-to-device access is blocked by network policy, Neat Pulse becomes the fallback path for status and configuration on Neat devices. Confirm with the platform team which access mode is active for a given site before troubleshooting connectivity issues as if it were a device fault.

## 7. Firmware Upgrade SOP

1. Check the device's current `firmware_version` against the current baseline for its model.
2. Firmware is intentionally **never** auto-healed — schedule updates during a maintenance window, not live.
3. Trigger the firmware update via the web admin API (or Neat Pulse for fleet-wide rollouts).
4. After the update completes and the device reboots, re-verify `firmware_version` matches the target baseline before closing out the maintenance ticket.
5. If a device repeatedly fails to update, escalate to hardware support — do not retry indefinitely.
