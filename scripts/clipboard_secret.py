"""Short-lived Windows clipboard handling for an explicitly approved secret."""
from __future__ import annotations

import ctypes
import os
import time


class ClipboardError(RuntimeError):
    pass


class WindowsClipboard:
    format_unicode = 13
    alloc_moveable = 0x0002
    alloc_zero_init = 0x0040

    def __init__(self):
        if os.name != "nt":
            raise ClipboardError("剪贴板自动清除目前只支持 Windows")
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        self.user32.OpenClipboard.restype = ctypes.c_int
        self.user32.EmptyClipboard.argtypes = []
        self.user32.EmptyClipboard.restype = ctypes.c_int
        self.user32.CloseClipboard.argtypes = []
        self.user32.CloseClipboard.restype = ctypes.c_int
        self.user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        self.user32.SetClipboardData.restype = ctypes.c_void_p
        self.user32.GetClipboardSequenceNumber.argtypes = []
        self.user32.GetClipboardSequenceNumber.restype = ctypes.c_uint
        self.kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        self.kernel32.GlobalAlloc.restype = ctypes.c_void_p
        self.kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        self.kernel32.GlobalLock.restype = ctypes.c_void_p
        self.kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        self.kernel32.GlobalUnlock.restype = ctypes.c_int
        self.kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        self.kernel32.GlobalFree.restype = ctypes.c_void_p

    def set_text(self, text: str) -> None:
        if not self.user32.OpenClipboard(None):
            raise ClipboardError("无法打开剪贴板")
        try:
            self.user32.EmptyClipboard()
            raw = text.encode("utf-16-le") + b"\x00\x00"
            handle = self.kernel32.GlobalAlloc(self.alloc_moveable | self.alloc_zero_init, len(raw))
            if not handle:
                raise ClipboardError("无法分配剪贴板内存")
            pointer = self.kernel32.GlobalLock(handle)
            if not pointer:
                self.kernel32.GlobalFree(handle)
                raise ClipboardError("无法锁定剪贴板内存")
            ctypes.memmove(pointer, raw, len(raw))
            self.kernel32.GlobalUnlock(handle)
            if not self.user32.SetClipboardData(self.format_unicode, handle):
                self.kernel32.GlobalFree(handle)
                raise ClipboardError("无法写入剪贴板")
        finally:
            self.user32.CloseClipboard()

    def clear(self) -> None:
        if self.user32.OpenClipboard(None):
            try:
                self.user32.EmptyClipboard()
            finally:
                self.user32.CloseClipboard()

    def sequence(self) -> int:
        return int(self.user32.GetClipboardSequenceNumber())


def copy_with_countdown(text: str, seconds: int = 30, clipboard=None, sleep=time.sleep) -> dict:
    if seconds < 1 or seconds > 600:
        raise ValueError("清除倒计时必须在 1 到 600 秒之间")
    clipboard = clipboard or WindowsClipboard()
    clipboard.set_text(text)
    initial = clipboard.sequence()
    started = time.monotonic()
    cleared = "timeout"
    while time.monotonic() - started < seconds:
        if clipboard.sequence() != initial:
            cleared = "clipboard-changed"
            break
        sleep(0.25)
    clipboard.clear()
    return {"status": "copied-and-cleared", "clear_reason": cleared, "seconds": seconds, "value_exposed": False}
