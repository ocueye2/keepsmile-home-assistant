"""Keepsmile KS03 BLE protocol.

Pure-Python packet builders with no Home Assistant imports, so they can be
unit-tested on their own (see tests/test_protocol.py).

Two controller generations exist and they speak different protocols:

* ``KS03-XXXX`` ("old") -- GATT service FFF0, write characteristic FFF3,
  packets framed ``7E ... EF``.
* ``KS03~XXXX`` ("new") -- GATT service AFD0, write characteristic AFD1
  (notify AFD2), packets framed with a leading id byte and its nibble-flip
  (``5A ... A5``, ``5B ... B5``, ``5C ... C5``).

Sources (reverse engineering by others, credited in the README):
cheshire (themooer1), the KS03~ HackMD protocol notes, an iPhone HCI
capture write-up (wahbi.dev), and a KS03 protocol gist. Where sources
disagree on scaling, captured app traffic wins: RGB and brightness on the
new generation are 0-255, not 0-100.
"""

from __future__ import annotations

from enum import StrEnum


class Generation(StrEnum):
    """Controller generation, decided by Bluetooth name / GATT services."""

    OLD = "old"  # KS03-XXXX, FFF0/FFF3, 7E..EF packets
    NEW = "new"  # KS03~XXXX, AFD0/AFD1, 5A/5B/5C packets


# Full 128-bit UUIDs (16-bit short forms FFF0/FFF3 and AFD0/AFD1).
OLD_SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
OLD_WRITE_UUID = "0000fff3-0000-1000-8000-00805f9b34fb"
NEW_SERVICE_UUID = "0000afd0-0000-1000-8000-00805f9b34fb"
NEW_WRITE_UUID = "0000afd1-0000-1000-8000-00805f9b34fb"
NEW_NOTIFY_UUID = "0000afd2-0000-1000-8000-00805f9b34fb"

SERVICE_UUIDS = (OLD_SERVICE_UUID, NEW_SERVICE_UUID)

# Built-in effects. New generation: profile ids 0x80..0x96 (23 profiles).
NEW_EFFECTS: tuple[str, ...] = (
    "Seven color jumping",
    "RGB jumping",
    "Pulsating seven colors",
    "Pulsating RGB",
    "Pulsating red",
    "Pulsating green",
    "Pulsating blue",
    "Pulsating yellow",
    "Pulsating cyan",
    "Pulsating purple",
    "Pulsating white",
    "Pulsating red/green",
    "Pulsating red/blue",
    "Pulsating green/blue",
    "Seven color strobe",
    "RGB strobe",
    "Red strobe",
    "Green strobe",
    "Blue strobe",
    "Yellow strobe",
    "Cyan strobe",
    "Purple strobe",
    "White strobe",
)

# Old generation: the six modes on the IR remote / in the app.
OLD_EFFECTS: tuple[str, ...] = (
    "Jump 7",
    "Jump 3",
    "Fade 7",
    "Fade 3",
    "Flash",
    "Auto",
)


def effects_for(generation: Generation) -> tuple[str, ...]:
    return NEW_EFFECTS if generation is Generation.NEW else OLD_EFFECTS


def generation_from_name(name: str | None) -> Generation | None:
    """Guess the generation from the advertised Bluetooth name."""
    if not name:
        return None
    if name.startswith("KS03~") or name.startswith("KS04~"):
        return Generation.NEW
    if name.startswith(("KS03-", "KS04-")):
        return Generation.OLD
    return None


def is_keepsmile_name(name: str | None) -> bool:
    return bool(name) and name.startswith(("KS03-", "KS03~", "KS04-", "KS04~"))


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


def _pct(value_0_255: int) -> int:
    """Scale a 0-255 value to the 0-100 range some packets use."""
    return round(_clamp(value_0_255, 0, 255) * 100 / 255)


# ---------------------------------------------------------------------------
# New generation (KS03~)
# ---------------------------------------------------------------------------


def new_power(on: bool) -> bytes:
    return bytes((0x5B, 0xF0 if on else 0x0F, 0x00, 0xB5))


def new_color(red: int, green: int, blue: int, brightness: int) -> bytes:
    """Solid color. RGB and brightness are 0-255 (captured app traffic)."""
    return bytes(
        (
            0x5A,
            0x00,
            0x01,
            _clamp(red, 0, 255),
            _clamp(green, 0, 255),
            _clamp(blue, 0, 255),
            0x00,  # white channel, unused on RGB strips
            _clamp(brightness, 0, 255),
            0x00,  # unknown; app sends 00 or FF with no visible difference
            0xA5,
        )
    )


def new_effect(effect: str, speed: int, brightness: int) -> bytes:
    """Built-in profile. ``speed`` is 0-100, ``brightness`` is 0-255."""
    index = NEW_EFFECTS.index(effect)
    return bytes(
        (
            0x5C,
            0x00,
            0x80 + index,
            _clamp(speed, 0, 100),
            _clamp(brightness, 0, 255),
            0x00,
            0xC5,
        )
    )


# ---------------------------------------------------------------------------
# Old generation (KS03-)
# ---------------------------------------------------------------------------


def old_power(on: bool) -> bytes:
    if on:
        return bytes.fromhex("7e0404f00101ff00ef")
    return bytes.fromhex("7e0404100100ff00ef")


def old_color(red: int, green: int, blue: int) -> bytes:
    """Solid color, RGB 0-255. Brightness is a separate packet."""
    return bytes(
        (
            0x7E,
            0x07,
            0x05,
            0x03,
            _clamp(red, 0, 255),
            _clamp(green, 0, 255),
            _clamp(blue, 0, 255),
            0x00,
            0xEF,
        )
    )


def old_brightness(brightness: int) -> bytes:
    """Brightness packet; the strip takes 0-100, HA gives 0-255."""
    return bytes((0x7E, 0x04, 0x01, _pct(brightness), 0xFF, 0xFF, 0xFF, 0x00, 0xEF))


def old_speed(speed: int) -> bytes:
    """Effect speed packet, 0-100."""
    return bytes(
        (0x7E, 0x04, 0x02, _clamp(speed, 0, 100), 0xFF, 0xFF, 0xFF, 0x00, 0xEF)
    )


def old_effect(effect: str) -> bytes:
    index = OLD_EFFECTS.index(effect)
    return bytes((0x7E, 0x05, 0x03, 0x80 + index, 0x03, 0xFF, 0xFF, 0x00, 0xEF))


# ---------------------------------------------------------------------------
# State -> packet sequence
# ---------------------------------------------------------------------------


def build_packets(
    generation: Generation,
    *,
    on: bool,
    brightness: int,
    rgb: tuple[int, int, int],
    effect: str | None,
    effect_speed: int,
) -> list[bytes]:
    """Packets that put the strip into the requested state, in send order."""
    if not on:
        return [new_power(False) if generation is Generation.NEW else old_power(False)]

    if generation is Generation.NEW:
        packets = [new_power(True)]
        if effect in NEW_EFFECTS:
            packets.append(new_effect(effect, effect_speed, brightness))
        else:
            packets.append(new_color(*rgb, brightness))
        return packets

    packets = [old_power(True)]
    if effect in OLD_EFFECTS:
        # Order matters on this generation: scene, then speed, then brightness.
        packets.append(old_effect(effect))
        packets.append(old_speed(effect_speed))
    else:
        packets.append(old_color(*rgb))
    packets.append(old_brightness(brightness))
    return packets
