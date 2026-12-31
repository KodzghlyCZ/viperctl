"""Linux hidraw backend for the V770 control interface."""

from __future__ import annotations

import fcntl
import os
from pathlib import Path

from .hid import HidError, expect_report
from .protocol import CMD_GET_FIRMWARE, FEATURE_REPORT_LEN, PID, VID, feature_packet

HID_DIR = Path("/sys/class/hidraw")


def _ioc(direction: int, type_: str, number: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord(type_) << 8) | number


def hidiocsfeature(length: int) -> int:
    return _ioc(3, "H", 0x06, length)


def hidiocgfeature(length: int) -> int:
    return _ioc(3, "H", 0x07, length)


class LinuxFeatureDevice:
    def __init__(self, fd: int, path: str):
        self._fd = fd
        self.path = path

    @classmethod
    def open(cls) -> "LinuxFeatureDevice":
        last_error = None
        for path in _candidate_paths():
            try:
                fd = os.open(path, os.O_RDWR)
            except OSError as exc:
                last_error = exc
                continue
            device = cls(fd, path)
            try:
                device.set_feature(feature_packet(CMD_GET_FIRMWARE))
                reply = device.get_feature()
                if len(reply) >= 2 and reply[1] == CMD_GET_FIRMWARE:
                    return device
            except HidError as exc:
                last_error = exc
            device.close()
        detail = f" ({last_error})" if last_error else ""
        raise HidError(
            "Patriot Viper V770 control interface not found"
            f"{detail}. On Linux, grant hidraw access or install the udev rule from the README."
        )

    def set_feature(self, packet: bytes) -> None:
        packet = expect_report(packet)
        buf = bytearray(packet)
        try:
            fcntl.ioctl(self._fd, hidiocsfeature(len(buf)), buf, True)
        except OSError as exc:
            raise HidError(f"HIDIOCSFEATURE failed: {exc}") from exc

    def get_feature(self) -> bytes:
        buf = bytearray(FEATURE_REPORT_LEN)
        try:
            fcntl.ioctl(self._fd, hidiocgfeature(len(buf)), buf, True)
        except OSError as exc:
            raise HidError(f"HIDIOCGFEATURE failed: {exc}") from exc
        return bytes(buf)

    def close(self) -> None:
        if self._fd >= 0:
            os.close(self._fd)
            self._fd = -1


def _candidate_paths() -> list[str]:
    if not HID_DIR.exists():
        return []
    matches: list[str] = []
    for entry in sorted(HID_DIR.iterdir()):
        device = entry / "device"
        ids = _read_ids(device)
        if ids != (VID, PID):
            continue
        # Prefer the vendor control interface when the descriptor is readable.
        report = device / "report_descriptor"
        path = f"/dev/{entry.name}"
        if report.exists() and b"\x06\x01\xff" in report.read_bytes():
            matches.insert(0, path)
        else:
            matches.append(path)
    return matches


def _read_ids(device: Path) -> tuple[int, int] | None:
    uevent = device / "uevent"
    if not uevent.exists():
        uevent = device / ".." / ".." / "uevent"
    if not uevent.exists():
        return None
    vendor = product = None
    for line in uevent.read_text(errors="ignore").splitlines():
        if line.startswith("HID_ID="):
            parts = line.split("=", 1)[1].split(":")
            if len(parts) == 3:
                vendor = int(parts[1], 16)
                product = int(parts[2], 16)
    if vendor is None or product is None:
        return None
    return vendor, product
