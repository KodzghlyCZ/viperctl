"""Command-line interface for viperctl."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .device import ViperV770
from .hid import HidError
from .protocol import (
    COLORS,
    EFFECTS,
    PALM_EFFECTS,
    ProtocolError,
    parse_hex_color,
    resolve_named,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="viperctl",
        description="Control Patriot Viper V770 lighting without the Windows GUI.",
    )
    parser.add_argument("--version", action="version", version=f"viperctl {__version__}")
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print machine-readable JSON")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", parents=[shared], help="read firmware, lighting, and palm-rest state")
    sub.add_parser("effects", parents=[shared], help="list keyboard and palm-rest effect names")

    set_parser = sub.add_parser("set", parents=[shared], help="change keyboard lighting")
    set_parser.add_argument("--effect", help="effect name or id")
    set_parser.add_argument("--color", help="color name or id")
    set_parser.add_argument("--brightness", type=int, help="0-50")
    set_parser.add_argument("--speed", type=int, help="0=slowest .. 10=fastest")
    set_parser.add_argument("--direction", type=int, help="direction value, usually 1-4")

    palm = sub.add_parser("palm", parents=[shared], help="change palm-rest lighting")
    palm.add_argument("--effect", help="palm effect name or id")
    palm.add_argument("--brightness", type=int, help="0-50")
    palm.add_argument("--speed", type=int, help="palm speed value")
    palm.add_argument("--color", help="named color or #RRGGBB")
    return parser


def emit(args, payload: dict, human: str) -> None:
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(human)


def fail(args, message: str, code: int = 1) -> int:
    if getattr(args, "json", False):
        print(json.dumps({"ok": False, "error": message}, indent=2))
    else:
        print(message, file=sys.stderr)
    return code


def format_status(status: dict) -> str:
    lighting = status["lighting"]
    palm = status["palm"]
    return "\n".join(
        [
            f"firmware: {status['firmware']}",
            f"game mode: {'on' if status['game_mode'] else 'off'}",
            (
                "keyboard: "
                f"{lighting['effect_name']}  "
                f"color={lighting['color_name']}  "
                f"brightness={lighting['brightness']}  "
                f"speed={lighting['speed']}  "
                f"direction={lighting['direction']}"
            ),
            (
                "palm: "
                f"{palm['effect_name']}  "
                f"color={palm['color']}  "
                f"brightness={palm['brightness']}  "
                f"speed={palm['speed']}"
            ),
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.json = bool(getattr(args, "json", False))

    if args.command == "effects":
        payload = {
            "keyboard": EFFECTS,
            "palm": PALM_EFFECTS,
            "colors": COLORS,
        }
        human = "\n".join(
            [
                "keyboard: " + ", ".join(EFFECTS),
                "palm: " + ", ".join(PALM_EFFECTS),
                "colors: " + ", ".join(COLORS),
            ]
        )
        emit(args, payload, human)
        return 0

    try:
        with ViperV770.open() as device:
            if args.command == "status":
                status = device.status()
                emit(args, status, format_status(status))
                return 0

            if args.command == "set":
                lighting = device.set_lighting(
                    effect=None if args.effect is None else resolve_named(args.effect, EFFECTS, "effect"),
                    color=None if args.color is None else resolve_named(args.color, COLORS, "color"),
                    brightness=args.brightness,
                    speed=args.speed,
                    direction=args.direction,
                )
                payload = lighting.to_dict()
                human = (
                    f"{lighting.effect_name}  color={lighting.color_name}  "
                    f"brightness={lighting.brightness}  speed={lighting.speed}  "
                    f"direction={lighting.direction}"
                )
                emit(args, payload, human)
                return 0

            if args.command == "palm":
                rgb = None if args.color is None else parse_hex_color(args.color)
                palm = device.set_palm(
                    effect=None
                    if args.effect is None
                    else resolve_named(args.effect, PALM_EFFECTS, "palm effect"),
                    brightness=args.brightness,
                    speed=args.speed,
                    red=None if rgb is None else rgb[0],
                    green=None if rgb is None else rgb[1],
                    blue=None if rgb is None else rgb[2],
                )
                payload = palm.to_dict()
                human = (
                    f"{palm.effect_name}  color={payload['color']}  "
                    f"brightness={palm.brightness}  speed={palm.speed}"
                )
                emit(args, payload, human)
                return 0
    except (HidError, ProtocolError) as exc:
        return fail(args, str(exc))

    return fail(args, f"unknown command {args.command}")
