"""High-level V770 device API."""

from __future__ import annotations

import time
from dataclasses import replace

from .hid import FeatureDevice, HidError, open_feature_device
from .protocol import (
    CMD_GET_FIRMWARE,
    CMD_GET_GAME_MODE,
    CMD_GET_LIGHTING,
    CMD_GET_PALM,
    CMD_GET_PROFILE,
    CMD_GET_REPORT_RATE,
    LightingState,
    PalmState,
    ProtocolError,
    build_lighting_packet,
    build_palm_packet,
    feature_packet,
    parse_lighting,
    parse_palm,
)


class ViperV770:
    def __init__(self, transport: FeatureDevice, settle_s: float = 0.05):
        self._transport = transport
        self._settle_s = settle_s

    @classmethod
    def open(cls) -> "ViperV770":
        return cls(open_feature_device())

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> "ViperV770":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def query(self, cmd: int) -> bytes:
        self._transport.set_feature(feature_packet(cmd))
        time.sleep(self._settle_s)
        return self._transport.get_feature()

    def get_lighting(self) -> LightingState:
        return parse_lighting(self.query(CMD_GET_LIGHTING))

    def set_lighting(
        self,
        *,
        effect: int | None = None,
        speed: int | None = None,
        brightness: int | None = None,
        color: int | None = None,
        direction: int | None = None,
    ) -> LightingState:
        current = self.get_lighting()
        next_state = replace(
            current,
            effect=current.effect if effect is None else effect,
            speed=current.speed if speed is None else speed,
            brightness=current.brightness if brightness is None else brightness,
            color=current.color if color is None else color,
            direction=current.direction if direction is None else direction,
        )
        self._transport.set_feature(build_lighting_packet(next_state))
        time.sleep(self._settle_s)
        applied = self.get_lighting()
        if (
            applied.effect != next_state.effect
            or applied.brightness != next_state.brightness
            or applied.color != next_state.color
        ):
            raise HidError("keyboard lighting did not change")
        return applied

    def get_palm(self) -> PalmState:
        return parse_palm(self.query(CMD_GET_PALM))

    def set_palm(
        self,
        *,
        effect: int | None = None,
        brightness: int | None = None,
        speed: int | None = None,
        red: int | None = None,
        green: int | None = None,
        blue: int | None = None,
    ) -> PalmState:
        current = self.get_palm()
        next_state = replace(
            current,
            effect=current.effect if effect is None else effect,
            brightness=current.brightness if brightness is None else brightness,
            speed=current.speed if speed is None else speed,
            red=current.red if red is None else red,
            green=current.green if green is None else green,
            blue=current.blue if blue is None else blue,
        )
        self._transport.set_feature(build_palm_packet(next_state))
        time.sleep(self._settle_s)
        applied = self.get_palm()
        if applied != next_state:
            raise HidError("palm-rest lighting did not change")
        return applied

    def status(self) -> dict:
        firmware = self.query(CMD_GET_FIRMWARE)
        profile = self.query(CMD_GET_PROFILE)
        report_rate = self.query(CMD_GET_REPORT_RATE)
        game_mode = self.query(CMD_GET_GAME_MODE)
        lighting = self.get_lighting()
        palm = self.get_palm()
        return {
            "firmware": f"{firmware[2]}.{firmware[3]}",
            "profile_raw": profile[2],
            "report_rate_raw": report_rate[2],
            "game_mode": bool(game_mode[2]),
            "lighting": lighting.to_dict(),
            "palm": palm.to_dict(),
        }


__all__ = ["HidError", "ProtocolError", "ViperV770"]
