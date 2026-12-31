"""Cross-platform HID feature-report access for the V770 control interface."""

from __future__ import annotations

import sys
from typing import Protocol

from .protocol import FEATURE_REPORT_LEN, FEATURE_USAGE_PAGE, PID, VID


class HidError(RuntimeError):
    pass


class FeatureDevice(Protocol):
    def set_feature(self, packet: bytes) -> None: ...
    def get_feature(self) -> bytes: ...
    def close(self) -> None: ...


def open_feature_device() -> FeatureDevice:
    if sys.platform.startswith("win"):
        from .hid_win import WindowsFeatureDevice

        return WindowsFeatureDevice.open()
    if sys.platform.startswith("linux"):
        from .hid_linux import LinuxFeatureDevice

        return LinuxFeatureDevice.open()
    raise HidError(f"unsupported platform: {sys.platform}")


def expect_report(packet: bytes) -> bytes:
    if len(packet) != FEATURE_REPORT_LEN:
        raise HidError(f"expected {FEATURE_REPORT_LEN}-byte feature report")
    return packet


__all__ = [
    "FEATURE_USAGE_PAGE",
    "PID",
    "VID",
    "FeatureDevice",
    "HidError",
    "open_feature_device",
]
