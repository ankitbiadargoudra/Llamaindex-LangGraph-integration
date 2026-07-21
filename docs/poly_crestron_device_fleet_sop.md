# Poly & Crestron Device Fleet — Admin & Troubleshooting Reference

**Applies to:** Poly Studio X30/X32/X50/X52/X70/X72/G62, Poly e60, Poly TC8/TC10, Poly Trio C60, Crestron TSS-770, Crestron TS-1070, Crestron TSW-1070
**Audience:** NOC Operators, UCC Operations, Platform Admins
**Source:** AV Device Intelligence Platform — Device Type Exploration, June 2026

## 1. Poly / HP Room Video Bars

Poly Studio X and G series bars expose the **VideoOS REST API**, authenticated with a **session cookie** (`POST /rest/session`, then reuse the returned cookie for subsequent calls). This is a full-capability API: read, config write, reboot, log pull, and factory reset are all supported. Devices are also manageable via the Poly Lens cloud platform.

| Model | Room size | Notes |
|---|---|---|
| Studio X30 / X32 | Small | X32 is the updated successor to X30 — same API surface |
| Studio X50 / X52 | Medium | X50 is the most common Poly bar in the enterprise fleet |
| Studio G62 | Mid-range | Sits between X50 and X70 in capability |
| Studio X70 / X72 | Large | Dual-screen, X72 is the updated successor to X70 |
| Poly e60 | Entry-level | May run an older firmware branch — confirm exact API version before assuming feature parity with Studio X |

All Studio X / G62 / e60 models support: full status read (firmware, network, call state), full configuration write, and reboot.

## 2. Poly Room Controllers & Audio

### 2.1 TC8 / TC10 touchscreen controllers
Paired with a Studio X bar for scheduling and call control. **Configuration changes are pushed through the paired bar's API, not the controller directly** — the controller itself only supports reading status, pairing state, and firmware version. Model TC8/TC10 as dependent devices: any write action targets the associated Studio X bar, never the controller.

### 2.2 Poly Trio C60 (conference speakerphone)
Audio-only device — **no camera, no video fields apply**. Uses **digest authentication**, which is different from the session-cookie auth used by Studio X. Supports status, call state, firmware, and audio configuration reads, plus writes to audio settings, NTP, and timezone. Treat as its own baseline class — do not reuse a Studio X or video-bar baseline for a Trio C60.

## 3. Crestron Touch Panels

Crestron panels expose a local REST/device API and can also be managed via XiO Cloud. Authentication uses TRACKID plus a cookie. There are two distinct roles in this fleet — **do not share a baseline between them**:

- **TSS series (TSS-770, TS-1070/TSS-1070) — scheduling only.** Reads status, online state, firmware, and schedule state. Writes are limited to scheduling configuration. No AV control capability.
- **TSW series (TSW-1070) — AV controller.** Reads status, firmware, AV state, and button configuration. Writes include full configuration, button mapping, and AV routing — a materially broader scope than TSS. Confirm a device's role (TSS vs TSW) before authoring or running any write action against it.

## 4. Safe vs. Risky Fields for Auto-Healing

Applies across the whole Poly and Crestron fleet, same policy as the Neat fleet:

- **Safe to auto-heal:** NTP server, timezone, auto-wake schedule, display brightness, audio defaults.
- **Never auto-heal:** firmware version, primary platform mode, hostname, network identity.
- **Always requires a human:** device with no write API, device in an active call, or a fix that failed on retry.

## 5. Troubleshooting Playbook

### 5.1 Poly Studio X — no video output
1. Confirm device status via the VideoOS REST API — check `status` and current call state.
2. Verify the session cookie used for the API call has not expired; re-authenticate via `POST /rest/session` if needed.
3. Check camera and display output configuration under the device's AV config.
4. Pull device logs via the REST API log-pull endpoint if the issue isn't visible in live status.
5. If unresolved remotely, escalate to a ServiceNow ticket with the diagnostic bundle.

### 5.2 Factory reset a Poly Studio X bar
1. Confirm the device is not in an active call.
2. Authenticate via `POST /rest/session`.
3. Call the factory reset endpoint on the VideoOS REST API.
4. After the device reboots, re-provision network, NTP, and AV configuration to baseline.

### 5.3 Crestron panel not responding to scheduling updates
1. Confirm whether the panel is a **TSS** (scheduling-only) or **TSW** (AV controller) model — this changes which API surface applies.
2. For TSS panels, scheduling config auto-updates nightly; check whether the panel missed its last sync window.
3. For TSW panels, confirm the write request targeted the AV-control endpoint, not the scheduling endpoint — the two panel types are not interchangeable.
4. If the panel is managed via XiO Cloud rather than direct API access, confirm cloud connectivity before assuming a device fault.

### 5.4 Why can't a TC8/TC10 be updated directly?
This is expected behavior, not a fault — TC8 and TC10 controllers route configuration writes through their paired Studio X bar. Attempting to write directly to the controller will not apply the change. Locate the paired bar and issue the configuration change there instead.

## 6. Firmware Upgrade SOP

1. Check current `firmware_version` against the baseline for the specific model (Studio X30/X32/X50/X52/X70/X72/G62/e60, TC8/TC10, Trio C60, TSS-770/TS-1070, or TSW-1070 all track firmware independently).
2. Firmware is never auto-healed — schedule the update for a maintenance window.
3. Trigger the update via the device's native API (VideoOS REST for Poly, device API or XiO Cloud for Crestron).
4. Re-verify the firmware version after reboot before closing the maintenance ticket.
5. Repeated failures should be escalated to hardware support rather than retried indefinitely.
