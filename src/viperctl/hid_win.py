"""Windows HID backend using hid.dll and SetupAPI."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from .hid import HidError, expect_report
from .protocol import FEATURE_REPORT_LEN, FEATURE_USAGE_PAGE, PID, VID

hid = ctypes.WinDLL("hid")
setupapi = ctypes.WinDLL("setupapi")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
INVALID_HANDLE = ctypes.c_void_p(-1).value


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", wintypes.BYTE * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wintypes.ULONG),
        ("VendorID", wintypes.USHORT),
        ("ProductID", wintypes.USHORT),
        ("VersionNumber", wintypes.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT),
        ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetAttributes.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetAttributes.restype = wintypes.BOOL
hid.HidD_GetPreparsedData.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_GetPreparsedData.restype = wintypes.BOOL
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidD_FreePreparsedData.restype = wintypes.BOOL
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidP_GetCaps.restype = ctypes.c_long
hid.HidD_SetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_SetFeature.restype = wintypes.BOOL
hid.HidD_GetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_GetFeature.restype = wintypes.BOOL

setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID),
    wintypes.LPCWSTR,
    wintypes.HWND,
    wintypes.DWORD,
]
setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(GUID),
    wintypes.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
kernel32.CreateFileW.restype = ctypes.c_void_p
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.CloseHandle.restype = wintypes.BOOL


class WindowsFeatureDevice:
    def __init__(self, handle: int, path: str):
        self._handle = handle
        self.path = path

    @classmethod
    def open(cls) -> "WindowsFeatureDevice":
        guid = GUID()
        hid.HidD_GetHidGuid(ctypes.byref(guid))
        info = setupapi.SetupDiGetClassDevsW(
            ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
        )
        if not info or info == INVALID_HANDLE:
            raise HidError("could not enumerate HID devices")

        index = 0
        try:
            while True:
                iface = SP_DEVICE_INTERFACE_DATA()
                iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
                if not setupapi.SetupDiEnumDeviceInterfaces(
                    info, None, ctypes.byref(guid), index, ctypes.byref(iface)
                ):
                    break
                needed = wintypes.DWORD()
                setupapi.SetupDiGetDeviceInterfaceDetailW(
                    info, ctypes.byref(iface), None, 0, ctypes.byref(needed), None
                )
                detail = ctypes.create_string_buffer(needed.value)
                cb = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
                ctypes.cast(detail, ctypes.POINTER(wintypes.DWORD)).contents.value = cb
                if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                    info, ctypes.byref(iface), detail, needed.value, None, None
                ):
                    index += 1
                    continue
                path = ctypes.wstring_at(ctypes.addressof(detail) + 4)
                index += 1
                handle = kernel32.CreateFileW(
                    path,
                    GENERIC_READ | GENERIC_WRITE,
                    FILE_SHARE_READ | FILE_SHARE_WRITE,
                    None,
                    OPEN_EXISTING,
                    0,
                    None,
                )
                if handle is None or handle == INVALID_HANDLE:
                    continue
                if _is_v770_feature_interface(handle):
                    return cls(handle, path)
                kernel32.CloseHandle(handle)
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(info)
        raise HidError("Patriot Viper V770 control interface not found")

    def set_feature(self, packet: bytes) -> None:
        packet = expect_report(packet)
        buf = (ctypes.c_ubyte * FEATURE_REPORT_LEN).from_buffer_copy(packet)
        if not hid.HidD_SetFeature(self._handle, buf, FEATURE_REPORT_LEN):
            raise HidError(f"HidD_SetFeature failed ({ctypes.get_last_error()})")

    def get_feature(self) -> bytes:
        buf = (ctypes.c_ubyte * FEATURE_REPORT_LEN)()
        if not hid.HidD_GetFeature(self._handle, buf, FEATURE_REPORT_LEN):
            raise HidError(f"HidD_GetFeature failed ({ctypes.get_last_error()})")
        return bytes(buf)

    def close(self) -> None:
        if self._handle:
            kernel32.CloseHandle(self._handle)
            self._handle = 0


def _is_v770_feature_interface(handle: int) -> bool:
    attrs = HIDD_ATTRIBUTES()
    attrs.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
    if not hid.HidD_GetAttributes(handle, ctypes.byref(attrs)):
        return False
    if attrs.VendorID != VID or attrs.ProductID != PID:
        return False
    preparsed = ctypes.c_void_p()
    if not hid.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
        return False
    try:
        caps = HIDP_CAPS()
        hid.HidP_GetCaps(preparsed, ctypes.byref(caps))
        return (
            caps.UsagePage == FEATURE_USAGE_PAGE
            and caps.FeatureReportByteLength == FEATURE_REPORT_LEN
        )
    finally:
        hid.HidD_FreePreparsedData(preparsed)
