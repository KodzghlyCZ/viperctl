"""Packet helpers for the Patriot Viper V770 HID protocol."""

from __future__ import annotations

from dataclasses import asdict, dataclass

VID = 0x04D9
PID = 0xA12E
FEATURE_USAGE_PAGE = 0xFF01
FEATURE_REPORT_LEN = 9

CMD_SET_LIGHTING = 0x08
CMD_SET_PALM = 0x07
CMD_GET_FIRMWARE = 0x80
CMD_GET_PROFILE = 0x81
CMD_GET_REPORT_RATE = 0x84
CMD_GET_PALM = 0x87
CMD_GET_LIGHTING = 0x88
CMD_GET_GAME_MODE = 0x89

TARGET_KEYBOARD = 0x01
TARGET_PALM = 0x02

BRIGHTNESS_MIN = 0
BRIGHTNESS_MAX = 50
SPEED_MIN = 0
SPEED_MAX = 10

EFFECTS = {
    "static": 0x01,
    "breathing": 0x02,
    "wave": 0x03,
    "reactive": 0x04,
    "sidewinder": 0x05,
    "ripple": 0x06,
    "spectrum": 0x08,
    "raindrop": 0x0A,
    "vortex": 0x0B,
    "spotlight": 0x0C,
    "radar": 0x0D,
    "profile1": 0x33,
    "profile2": 0x34,
    "profile3": 0x35,
    "profile4": 0x36,
    "profile5": 0x37,
}
EFFECT_NAMES = {value: name for name, value in EFFECTS.items()}

PALM_EFFECTS = {
    "static": 0x00,
    "breathing": 0x01,
    "vortex": 0x02,
    "wave": 0x03,
}
PALM_EFFECT_NAMES = {value: name for name, value in PALM_EFFECTS.items()}

COLORS = {
    "red": 0x01,
    "green": 0x02,
    "yellow": 0x03,
    "blue": 0x04,
    "cyan": 0x05,
    "magenta": 0x06,
    "white": 0x07,
    "rainbow": 0x08,
}
COLOR_NAMES = {value: name for name, value in COLORS.items()}
COLOR_RGB = {
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "yellow": (255, 255, 0),
    "blue": (0, 0, 255),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "white": (255, 255, 255),
}


class ProtocolError(ValueError):
    pass


def checksum(packet: bytes | bytearray) -> int:
    if len(packet) < 8:
        raise ProtocolError("feature packet must be at least 8 bytes before checksum")
    return (0xFF - (sum(packet[:8]) & 0xFF)) & 0xFF


def feature_packet(cmd: int, payload: bytes = b"") -> bytes:
    body = bytes([0x00, cmd & 0xFF]) + payload
    if len(body) > 8:
        raise ProtocolError("feature payload is too long")
    body = body + bytes(8 - len(body))
    return body + bytes([checksum(body)])


def parse_hex_color(value: str) -> tuple[int, int, int]:
    text = value.strip().lower()
    if text in COLOR_RGB:
        return COLOR_RGB[text]
    if text.startswith("#"):
        text = text[1:]
    if len(text) != 6:
        raise ProtocolError("color must be a name or #RRGGBB")
    try:
        return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except ValueError as exc:
        raise ProtocolError("color must be a name or #RRGGBB") from exc


def resolve_named(value: str | int, table: dict[str, int], kind: str) -> int:
    if isinstance(value, int):
        if value not in table.values():
            raise ProtocolError(f"unknown {kind} id {value}")
        return value
    key = str(value).strip().lower().replace(" ", "").replace("-", "").replace("_", "")
    aliases = {name.replace("_", ""): ident for name, ident in table.items()}
    if key.startswith("lighting") and key[8:] in aliases:
        key = key[8:]
    if key.isdigit():
        return resolve_named(int(key), table, kind)
    if key not in aliases:
        known = ", ".join(table)
        raise ProtocolError(f"unknown {kind} {value!r}; expected one of: {known}")
    return aliases[key]


def clamp(value: int, low: int, high: int, kind: str) -> int:
    if value < low or value > high:
        raise ProtocolError(f"{kind} must be {low}-{high}")
    return value


def speed_to_wire(speed: int) -> int:
    """CLI speed is 0=slowest .. 10=fastest. The keyboard wire value is inverted."""
    return SPEED_MAX - clamp(speed, SPEED_MIN, SPEED_MAX, "speed")


def speed_from_wire(wire: int) -> int:
    return SPEED_MAX - clamp(wire, SPEED_MIN, SPEED_MAX, "wire speed")


@dataclass(frozen=True)
class LightingState:
    effect: int
    speed: int
    brightness: int
    color: int
    direction: int

    @property
    def effect_name(self) -> str:
        return EFFECT_NAMES.get(self.effect, f"0x{self.effect:02x}")

    @property
    def color_name(self) -> str:
        return COLOR_NAMES.get(self.color, f"0x{self.color:02x}")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["effect_name"] = self.effect_name
        data["color_name"] = self.color_name
        return data


@dataclass(frozen=True)
class PalmState:
    effect: int
    brightness: int
    speed: int
    mode: int
    red: int
    green: int
    blue: int

    @property
    def effect_name(self) -> str:
        return PALM_EFFECT_NAMES.get(self.effect, f"0x{self.effect:02x}")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["effect_name"] = self.effect_name
        data["color"] = f"#{self.red:02x}{self.green:02x}{self.blue:02x}"
        return data


def parse_lighting(response: bytes) -> LightingState:
    if len(response) < 8:
        raise ProtocolError("short lighting response")
    return LightingState(
        effect=response[3],
        speed=speed_from_wire(response[4]),
        brightness=response[5],
        color=response[6],
        direction=response[7],
    )


def build_lighting_packet(state: LightingState) -> bytes:
    """Build a keyboard lighting set report.

    The official Windows app writes brightness 0 here. This builder sends the
    real 0-50 brightness so CLI changes actually stick.
    """
    body = bytes(
        [
            0x00,
            CMD_SET_LIGHTING,
            TARGET_KEYBOARD,
            state.effect & 0xFF,
            speed_to_wire(state.speed),
            clamp(state.brightness, BRIGHTNESS_MIN, BRIGHTNESS_MAX, "brightness"),
            state.color & 0xFF,
            state.direction & 0xFF,
        ]
    )
    return body + bytes([checksum(body)])


def parse_palm(response: bytes) -> PalmState:
    if len(response) < 9:
        raise ProtocolError("short palm response")
    return PalmState(
        effect=response[2],
        brightness=response[3],
        speed=response[4],
        mode=response[5],
        red=response[6],
        green=response[7],
        blue=response[8],
    )


def build_palm_packet(state: PalmState) -> bytes:
    return bytes(
        [
            0x00,
            CMD_SET_PALM,
            state.effect & 0xFF,
            clamp(state.brightness, BRIGHTNESS_MIN, BRIGHTNESS_MAX, "brightness"),
            clamp(state.speed, SPEED_MIN, SPEED_MAX, "speed"),
            state.mode & 0xFF,
            state.red & 0xFF,
            state.green & 0xFF,
            state.blue & 0xFF,
        ]
    )
