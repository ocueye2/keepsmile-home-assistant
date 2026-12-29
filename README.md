# Keepsmile LED for Home Assistant

Control Keepsmile Bluetooth LED strips directly from Home Assistant — no
Keepsmile app, no cloud account, no extra bridge hardware. The strip talks
Bluetooth LE to Home Assistant itself (or to an ESPHome Bluetooth proxy in
range of it).

> [themooer1/keepsmile_homeassistant](https://github.com/themooer1/keepsmile_homeassistant) and forks worked for me in the passed but kinda broke along the way so i made (vibecoded) my own (I just needed a quick fix)

## Supported strips

Keepsmile sold two controller generations under the same name, and they
speak different protocols. Both are supported, and the integration works
out which one you have from its Bluetooth services when it connects:

| Bluetooth name | Generation | GATT write characteristic |
| --- | --- | --- |
| `KS03-XXXX` | Older | `FFF3` (service `FFF0`) |
| `KS03~XXXX` | Newer | `AFD1` (service `AFD0`) |

`KS04-` / `KS04~` names are also discovered and will be tried, but only
`KS03` controllers are known to use these protocols — reports welcome.

> **Status:** v0.1.0 is built from the reverse-engineered protocol
> (see Credits) and packet-level tests, and has not yet been verified
> against real hardware by the author. If your strip does something
> unexpected, please open an issue with its Bluetooth name (`KS03-…` or
> `KS03~…`) and what happened.

## Features

- On/off, brightness, and RGB color as a normal Home Assistant light
- Built-in effects:
  - Newer strips: all 23 app profiles (jumping, pulsating, strobe, …)
  - Older strips: the 6 remote modes (Jump 7/3, Fade 7/3, Flash, Auto)
- An **Effect speed** slider (0–100%) on the device page
- Automatic Bluetooth discovery — the strip should just appear under
  **Settings → Devices & services**
- State is remembered across Home Assistant restarts
- The Bluetooth connection is released after 45 idle seconds, so the
  Keepsmile phone app can still connect when Home Assistant isn't using
  the strip

Not supported (yet): music/microphone sync and the on-strip timers.
Home Assistant automations cover timers better anyway.

## Requirements

- Home Assistant 2024.12 or newer with the **Bluetooth** integration set
  up, and a Bluetooth adapter (or ESPHome Bluetooth proxy) in range of
  the strip. Bluetooth proxies must have *active* connections enabled.
- The strip only accepts **one Bluetooth connection at a time**. Close
  the Keepsmile app (force-close it — it likes to hold the connection)
  before adding or controlling the strip from Home Assistant.

## Installation

### Marketplace (Home Assistant 2026.11+)

Go to **Settings → Marketplace → Add from link** and enter
`https://github.com/ocueye2/keepsmile-home-assistant`, then install
**Keepsmile LED** and restart Home Assistant. Your strip should then be
discovered automatically under **Settings → Devices & services**;
otherwise choose **Add integration → Keepsmile LED**.

### HACS

1. In HACS, open the ⋮ menu → **Custom repositories**.
2. Add `https://github.com/ocueye2/keepsmile-home-assistant` with
   category **Integration**.
3. Install **Keepsmile LED**, then restart Home Assistant.
4. Go to **Settings → Devices & services**. Your strip should be
   discovered automatically; otherwise choose **Add integration →
   Keepsmile LED** and pick it from the list (or enter its Bluetooth
   address manually).

### Manual

Copy `custom_components/keepsmile` into your Home Assistant
`config/custom_components/` folder, restart, then add the integration as
above.

## How it works / limitations

- **Optimistic state.** These controllers don't report their current
  state, so Home Assistant shows the last state it sent. If you change
  the strip with the IR remote or the app, Home Assistant won't know
  until you next control it from Home Assistant.
- **Availability** comes from Bluetooth advertisements: if the strip is
  unplugged or out of range, the entity shows as unavailable.
- Picking a solid color exits any running effect, matching the app.
  Changing brightness or effect speed while an effect is running
  re-sends the effect with the new value.

## Troubleshooting

- **Strip isn't discovered:** make sure it's powered, the Keepsmile app
  is closed, and Home Assistant's Bluetooth adapter/proxy is in range.
  Check **Settings → Devices & services → Bluetooth** to see what Home
  Assistant can hear. The strip should advertise as `KS03-…` or `KS03~…`.
- **"Could not connect":** almost always the phone app (or another phone)
  holding the single connection. Force-close the app and try again.
- **Colors look wrong / dim:** open an issue with your strip's Bluetooth
  name. The two generations scale color and brightness differently in
  some reverse-engineered write-ups, and a hardware report is the fastest
  way to pin it down.

## Development

Packet building lives in
`custom_components/keepsmile/protocol.py` with no Home Assistant imports,
so it can be tested anywhere:

```bash
python -m pytest tests/ -q
```

## Credits

Protocol reverse engineering this integration is built on:

- [cheshire](https://github.com/themooer1/cheshire) by themooer1 — API for
  Keepsmile lights, both KS03 generations
- [Keepsmile KS03~ protocol notes](https://hackmd.io/@SaturnKai/ByKvkSWTC)
  by SaturnKai — the 23 effect profiles and packet layouts
- [Reverse engineering the Bluetooth protocol of LED lights](https://wahbi.dev/blog/bluetooth-rgb-lights/)
  by Wahbi Said — captured app traffic confirming RGB/brightness scaling
- [Home Assistant issue #145934](https://github.com/home-assistant/core/issues/145934)
  — the `7E…EF` packet family used by the older generation

Not affiliated with Keepsmile. "Keepsmile" is used only to describe
compatibility.
