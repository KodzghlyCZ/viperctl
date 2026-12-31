import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viperctl.protocol import (  # noqa: E402
    LightingState,
    PalmState,
    build_lighting_packet,
    build_palm_packet,
    checksum,
    feature_packet,
    parse_lighting,
    parse_palm,
    resolve_named,
    EFFECTS,
)


class ProtocolTests(unittest.TestCase):
    def test_query_checksum(self):
        self.assertEqual(feature_packet(0x88), bytes.fromhex("008800000000000077"))

    def test_parse_live_lighting(self):
        state = parse_lighting(bytes.fromhex("008800010a32070200"))
        self.assertEqual(state.effect_name, "static")
        self.assertEqual(state.color_name, "white")
        self.assertEqual(state.brightness, 50)
        self.assertEqual(state.speed, 0)
        self.assertEqual(state.direction, 2)

    def test_lighting_packet_keeps_real_brightness(self):
        packet = build_lighting_packet(
            LightingState(effect=1, speed=0, brightness=40, color=1, direction=2)
        )
        self.assertEqual(packet[5], 40)
        self.assertEqual(packet[8], checksum(packet))

    def test_parse_live_palm(self):
        state = parse_palm(bytes.fromhex("008700320401ffffff"))
        self.assertEqual(state.effect_name, "static")
        self.assertEqual(state.brightness, 50)
        self.assertEqual((state.red, state.green, state.blue), (255, 255, 255))
        self.assertEqual(
            build_palm_packet(state),
            bytes.fromhex("000700320401ffffff"),
        )

    def test_effect_aliases(self):
        self.assertEqual(resolve_named("Lighting Profile 1", EFFECTS, "effect"), 0x33)
        self.assertEqual(resolve_named("profile1", EFFECTS, "effect"), 0x33)


if __name__ == "__main__":
    unittest.main()
