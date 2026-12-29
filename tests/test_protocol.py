"""Packet-level tests. No Home Assistant or hardware needed:

    python -m pytest tests/ -q
"""

import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components" / "keepsmile")
)

import protocol  # noqa: E402
from protocol import Generation  # noqa: E402


def test_generation_from_name():
    assert protocol.generation_from_name("KS03~BD006B") is Generation.NEW
    assert protocol.generation_from_name("KS03-1A2B3C") is Generation.OLD
    assert protocol.generation_from_name("SomethingElse") is None
    assert protocol.generation_from_name(None) is None


def test_new_power_matches_capture():
    assert protocol.new_power(True).hex() == "5bf000b5"
    assert protocol.new_power(False).hex() == "5b0f00b5"


def test_new_color_matches_capture():
    # Captured from the Keepsmile app: pure red, green, blue.
    assert protocol.new_color(255, 0, 0, 0x3A).hex() == "5a0001ff0000003a00a5"
    assert protocol.new_color(0, 255, 0, 0x64).hex() == "5a000100ff00006400a5"
    assert protocol.new_color(0, 0, 255, 0x64).hex() == "5a00010000ff006400a5"
    # Brightness is 0-255 on this generation, not 0-100.
    assert protocol.new_color(255, 255, 255, 255)[7] == 0xFF


def test_new_effect_profiles():
    assert len(protocol.NEW_EFFECTS) == 23
    first = protocol.new_effect(protocol.NEW_EFFECTS[0], speed=50, brightness=255)
    last = protocol.new_effect(protocol.NEW_EFFECTS[-1], speed=50, brightness=255)
    assert first.hex() == "5c008032ff00c5"  # profile 0x80
    assert last[2] == 0x96  # profile 0x96


def test_old_packets():
    assert protocol.old_power(True).hex() == "7e0404f00101ff00ef"
    assert protocol.old_power(False).hex() == "7e0404100100ff00ef"
    assert protocol.old_color(0, 0, 255).hex() == "7e0705030000ff00ef"
    assert protocol.old_color(128, 0, 255).hex() == "7e0705038000ff00ef"
    # Brightness scales 0-255 (HA) down to 0-100 (strip).
    assert protocol.old_brightness(255)[3] == 100
    assert protocol.old_brightness(0)[3] == 0
    assert protocol.old_speed(100)[3] == 100
    assert protocol.old_effect("Jump 7").hex() == "7e05038003ffff00ef"
    assert protocol.old_effect("Auto")[3] == 0x85


def test_build_packets_off_is_single_packet():
    for generation in Generation:
        packets = protocol.build_packets(
            generation,
            on=False,
            brightness=255,
            rgb=(255, 0, 0),
            effect="Jump 7",
            effect_speed=50,
        )
        assert len(packets) == 1


def test_build_packets_new_color_and_effect():
    packets = protocol.build_packets(
        Generation.NEW,
        on=True,
        brightness=128,
        rgb=(255, 0, 0),
        effect=None,
        effect_speed=50,
    )
    assert [p.hex() for p in packets] == ["5bf000b5", "5a0001ff0000008000a5"]

    packets = protocol.build_packets(
        Generation.NEW,
        on=True,
        brightness=255,
        rgb=(255, 0, 0),
        effect="RGB strobe",
        effect_speed=25,
    )
    assert packets[1][0] == 0x5C


def test_build_packets_old_effect_order():
    packets = protocol.build_packets(
        Generation.OLD,
        on=True,
        brightness=255,
        rgb=(255, 0, 0),
        effect="Fade 7",
        effect_speed=40,
    )
    # power, scene, speed, brightness
    assert [p[2] for p in packets] == [0x04, 0x03, 0x02, 0x01]


def test_clamping():
    assert protocol.new_color(999, -5, 0, 999)[3:8] == bytes((255, 0, 0, 0, 255))
    assert protocol.old_speed(999)[3] == 100
