"""Command-line interface for viperctl."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from viper import (
    COLORS,
    EFFECTS,
    PALM_EFFECTS,
    HidError,
    ProtocolError,
    ViperV770,
    parse_hex_color,
)
from viper.protocol import MACRO_SIZE, is_hex_color, parse_on_off, resolve_named

from . import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="viperctl",
        description="Control Patriot Viper V770 lighting and settings without the Windows GUI.",
    )
    parser.add_argument("--version", action="version", version=f"viperctl {__version__}")
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print machine-readable JSON")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", parents=[shared], help="read firmware, settings, lighting, and palm-rest state")
    sub.add_parser("effects", parents=[shared], help="list keyboard and palm-rest effect names")

    set_parser = sub.add_parser("set", parents=[shared], help="change keyboard lighting")
    set_parser.add_argument("--effect", help="effect name or id")
    set_parser.add_argument("--color", help="named color, id, or #RRGGBB")
    set_parser.add_argument("--brightness", type=int, help="0-50")
    set_parser.add_argument("--speed", type=int, help="0=slowest .. 10=fastest")
    set_parser.add_argument("--direction", type=int, help="direction value, usually 1-4")

    palm = sub.add_parser("palm", parents=[shared], help="change palm-rest lighting")
    palm.add_argument("--effect", help="palm effect name or id")
    palm.add_argument("--brightness", type=int, help="0-50")
    palm.add_argument("--speed", type=int, help="palm speed value")
    palm.add_argument("--color", help="named color or #RRGGBB")

    keys = sub.add_parser("keys", parents=[shared], help="list per-key profile colors")
    keys.add_argument("--profile", type=int, default=1, help="lighting profile 1-5")

    key = sub.add_parser("key", parents=[shared], help="set individual key colors")
    key.add_argument("--key", action="append", default=[], help="key name or slotN")
    key.add_argument("--all", action="store_true", help="paint every mapped key")
    key.add_argument("--color", required=True, help="named color or #RRGGBB")
    key.add_argument("--profile", type=int, default=1, help="lighting profile 1-5")
    key.add_argument("--brightness", type=int, help="0-50")

    game = sub.add_parser("game", parents=[shared], help="read or set game mode")
    game.add_argument("state", nargs="?", help="on or off")

    winlock = sub.add_parser("winlock", parents=[shared], help="read or set Windows key lock")
    winlock.add_argument("state", nargs="?", help="on or off")

    rate = sub.add_parser("rate", parents=[shared], help="read or set report rate")
    rate.add_argument("hz", nargs="?", type=int, help="125, 250, 500, or 1000")

    response = sub.add_parser("response", parents=[shared], help="read or set response time")
    response.add_argument("ms", nargs="?", type=int, help="2, 4, 8, 10, 16, or 20")

    keymap = sub.add_parser("keymap", parents=[shared], help="list or change the onboard key map")
    keymap.add_argument("--key", help="key name or slotN")
    keymap.add_argument("--to", help="remap to a single key")
    keymap.add_argument("--combo", help="remap to up to three keys, comma-separated")
    keymap.add_argument("--media", help="remap to a media action")
    keymap.add_argument("--macro", type=int, help="remap to macro slot 0-31")
    keymap.add_argument("--disable", action="store_true", help="disable the key")
    keymap.add_argument("--enable", action="store_true", help="enable the key")
    keymap.add_argument("--reset", action="store_true", help="restore the key from the saved default map")

    macro = sub.add_parser("macro", parents=[shared], help="list, export, import, or clear onboard macros")
    macro.add_argument("--slot", type=int, help="macro slot 0-31")
    macro.add_argument("--clear", action="store_true", help="clear the selected macro slot")
    macro.add_argument("--export", help="write the selected macro to a file")
    macro.add_argument("--import", dest="import_path", help="write a 192-byte macro file to the selected slot")

    backup = sub.add_parser("backup", parents=[shared], help="save lighting, settings, keymap, and macros")
    backup.add_argument("path", nargs="?", help="backup JSON path")

    restore = sub.add_parser("restore", parents=[shared], help="restore a backup JSON file")
    restore.add_argument("path", help="backup JSON path")

    reset = sub.add_parser("reset", parents=[shared], help="factory-reset the keyboard")
    reset.add_argument("--yes", action="store_true", help="confirm the factory reset")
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
    rate = status.get("report_rate")
    response = status.get("response_ms")
    return "\n".join(
        [
            f"firmware: {status['firmware']}",
            f"report rate: {rate} Hz" if rate is not None else f"report rate: raw {status['report_rate_raw']}",
            f"response: {response} ms" if response is not None else f"response: raw {status['response_raw']}",
            f"game mode: {'on' if status['game_mode'] else 'off'}",
            f"windows key lock: {'on' if status['windows_key_lock'] else 'off'}",
            (
                "keyboard: "
                f"{lighting['effect_name']}  "
                f"color={lighting.get('palette_rgb', lighting['color_name'])}  "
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
                + (
                    f"  readback={palm['readback_color']}"
                    if palm.get("readback_color") and palm["readback_color"] != palm["color"]
                    else ""
                )
            ),
        ]
    )


def _split_combo(value: str) -> list[str]:
    keys = [part.strip() for part in value.split(",") if part.strip()]
    if not keys:
        raise ProtocolError("combo must contain 1-3 keys")
    return keys


def _macro_bytes(path: str) -> bytes:
    raw = Path(path).read_bytes()
    if len(raw) == MACRO_SIZE:
        return raw
    text = raw.decode("utf-8").strip()
    if text.startswith("{"):
        data = json.loads(text)
        blob = data.get("data") or data.get("hex")
        if not isinstance(blob, str):
            raise ProtocolError("macro JSON must contain a data or hex field")
        text = blob
    payload = bytes.fromhex(text.replace(" ", "").replace("\n", ""))
    if len(payload) != MACRO_SIZE:
        raise ProtocolError(f"macro payload must be {MACRO_SIZE} bytes")
    return payload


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
                rgb = None
                color = None
                if args.color is not None:
                    if is_hex_color(args.color):
                        rgb = parse_hex_color(args.color)
                    else:
                        color = resolve_named(args.color, COLORS, "color")
                lighting = device.set_lighting(
                    effect=None if args.effect is None else resolve_named(args.effect, EFFECTS, "effect"),
                    color=color,
                    brightness=args.brightness,
                    speed=args.speed,
                    direction=args.direction,
                    rgb=rgb,
                )
                payload = lighting.to_dict()
                color_label = (
                    "#{:02x}{:02x}{:02x}".format(*rgb) if rgb is not None else lighting.color_name
                )
                human = (
                    f"{lighting.effect_name}  color={color_label}  "
                    f"brightness={lighting.brightness}  speed={lighting.speed}  "
                    f"direction={lighting.direction}"
                )
                emit(args, payload, human)
                return 0

            if args.command == "keys":
                keys = device.list_keys(args.profile)
                payload = {"profile": args.profile, "keys": keys}
                human = "\n".join(
                    f"{item['name']:16} slot={item['slot']:<3} {item['color']}"
                    for item in keys
                )
                emit(args, payload, human)
                return 0

            if args.command == "key":
                if not args.all and not args.key:
                    return fail(args, "choose --key NAME or --all")
                result = device.set_key_colors(
                    args.key,
                    parse_hex_color(args.color),
                    profile=args.profile,
                    brightness=args.brightness,
                    paint_all=args.all,
                )
                human = (
                    f"{result['effect']}  brightness={result['brightness']}  "
                    + ", ".join(f"{item['name']}={item['color']}" for item in result["keys"])
                )
                emit(args, result, human)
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

            if args.command == "game":
                if args.state is None:
                    enabled = device.get_game_mode()
                else:
                    enabled = device.set_game_mode(parse_on_off(args.state))
                payload = {"game_mode": enabled}
                emit(args, payload, f"game mode: {'on' if enabled else 'off'}")
                return 0

            if args.command == "winlock":
                if args.state is None:
                    locked = device.get_windows_lock()
                else:
                    locked = device.set_windows_lock(parse_on_off(args.state))
                payload = {"windows_key_lock": locked}
                emit(args, payload, f"windows key lock: {'on' if locked else 'off'}")
                return 0

            if args.command == "rate":
                if args.hz is None:
                    raw = device.get_report_rate()
                    payload = device.status()
                    payload = {
                        "report_rate": payload["report_rate"],
                        "report_rate_raw": raw,
                    }
                else:
                    payload = device.set_report_rate(args.hz)
                hz = payload["report_rate"]
                emit(args, payload, f"report rate: {hz} Hz" if hz is not None else f"report rate: raw {payload['report_rate_raw']}")
                return 0

            if args.command == "response":
                if args.ms is None:
                    raw = device.get_response_time()
                    status = device.status()
                    payload = {
                        "response_ms": status["response_ms"],
                        "response_raw": raw,
                    }
                else:
                    payload = device.set_response_time(args.ms)
                ms = payload["response_ms"]
                emit(args, payload, f"response: {ms} ms" if ms is not None else f"response: raw {payload['response_raw']}")
                return 0

            if args.command == "keymap":
                changing = any(
                    [
                        args.to is not None,
                        args.combo is not None,
                        args.media is not None,
                        args.macro is not None,
                        args.disable,
                        args.enable,
                        args.reset,
                    ]
                )
                if not changing:
                    keys = device.list_keymap()
                    payload = {"keys": keys}
                    human = "\n".join(
                        f"{item['name']:20} slot={item['slot']:<3} {item['record']}  "
                        f"{'on' if item['enabled'] else 'off'}"
                        for item in keys
                    )
                    emit(args, payload, human)
                    return 0
                if not args.key:
                    return fail(args, "choose --key NAME")
                result = device.remap_key(
                    args.key,
                    to=args.to,
                    combo=None if args.combo is None else _split_combo(args.combo),
                    media=args.media,
                    macro=args.macro,
                    disable=args.disable,
                    enable=args.enable,
                    reset=args.reset,
                )
                human = (
                    f"{result['name']}  slot={result['slot']}  "
                    f"{result['record']}  {'on' if result['enabled'] else 'off'}"
                )
                emit(args, result, human)
                return 0

            if args.command == "macro":
                if args.slot is None:
                    macros = device.list_macros()
                    payload = {"macros": macros}
                    human = "\n".join(
                        f"macro{item['slot']:<2}  {'empty' if item['empty'] else 'used'}"
                        for item in macros
                    )
                    emit(args, payload, human)
                    return 0
                if args.clear:
                    payload_bytes = device.clear_macro(args.slot)
                elif args.import_path:
                    payload_bytes = device.set_macro(args.slot, _macro_bytes(args.import_path))
                else:
                    payload_bytes = device.get_macro(args.slot)
                if args.export:
                    Path(args.export).write_bytes(payload_bytes)
                payload = {
                    "slot": args.slot,
                    "empty": payload_bytes == bytes([0xFF]) * MACRO_SIZE or payload_bytes == bytes(MACRO_SIZE),
                    "data": payload_bytes.hex(),
                    "export": args.export,
                }
                human = f"macro{args.slot}  {'empty' if payload['empty'] else 'used'}"
                if args.export:
                    human += f"  exported={args.export}"
                emit(args, payload, human)
                return 0

            if args.command == "backup":
                payload = device.backup(args.path)
                emit(args, {"path": payload["path"], "saved_at": payload["saved_at"]}, f"backup: {payload['path']}")
                return 0

            if args.command == "restore":
                status = device.restore(args.path)
                emit(args, status, format_status(status))
                return 0

            if args.command == "reset":
                if not args.yes:
                    return fail(args, "factory reset clears lighting, keymap, macros, and settings; rerun with --yes", 2)
                status = device.factory_reset()
                emit(args, status, format_status(status))
                return 0
    except (HidError, ProtocolError, OSError, ValueError, json.JSONDecodeError) as exc:
        return fail(args, str(exc))

    return fail(args, f"unknown command {args.command}")
