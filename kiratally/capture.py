"""Seeing a game window on Windows: list windows, take a snapshot for the
setup screen, and sample a small area many times a second for auto-counting.

Only Windows' own GDI functions are used (PrintWindow, StretchBlt), so there
is nothing extra to install. PrintWindow with PW_RENDERFULLCONTENT reads the
window's own picture, so the game window may be covered by other windows
(not minimized). If that gives a black picture, we fall back to copying what
is on screen at the window's position.
"""
from __future__ import annotations

import ctypes
import os
import struct
import sys
from ctypes import wintypes
from dataclasses import dataclass

SUPPORTED = sys.platform == "win32"

if SUPPORTED:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    HANDLE = ctypes.c_void_p
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _sig(fn, res, *args):
        fn.restype = res
        fn.argtypes = list(args)

    _sig(user32.EnumWindows, wintypes.BOOL, WNDENUMPROC, wintypes.LPARAM)
    _sig(user32.IsWindowVisible, wintypes.BOOL, wintypes.HWND)
    _sig(user32.IsWindow, wintypes.BOOL, wintypes.HWND)
    _sig(user32.IsIconic, wintypes.BOOL, wintypes.HWND)
    _sig(user32.GetWindowTextLengthW, ctypes.c_int, wintypes.HWND)
    _sig(user32.GetWindowTextW, ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    _sig(user32.GetWindowThreadProcessId, wintypes.DWORD, wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    _sig(user32.GetClientRect, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _sig(user32.ClientToScreen, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.POINT))
    _sig(user32.GetWindow, wintypes.HWND, wintypes.HWND, wintypes.UINT)
    _sig(user32.GetWindowLongW, ctypes.c_long, wintypes.HWND, ctypes.c_int)
    _sig(user32.GetDC, HANDLE, wintypes.HWND)
    _sig(user32.ReleaseDC, ctypes.c_int, wintypes.HWND, HANDLE)
    _sig(user32.PrintWindow, wintypes.BOOL, wintypes.HWND, HANDLE, wintypes.UINT)
    _sig(gdi32.CreateCompatibleDC, HANDLE, HANDLE)
    _sig(gdi32.CreateCompatibleBitmap, HANDLE, HANDLE, ctypes.c_int, ctypes.c_int)
    _sig(gdi32.SelectObject, HANDLE, HANDLE, HANDLE)
    _sig(gdi32.DeleteObject, wintypes.BOOL, HANDLE)
    _sig(gdi32.DeleteDC, wintypes.BOOL, HANDLE)
    _sig(gdi32.SetStretchBltMode, ctypes.c_int, HANDLE, ctypes.c_int)
    _sig(gdi32.SetBrushOrgEx, wintypes.BOOL, HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
    _sig(gdi32.StretchBlt, wintypes.BOOL, HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
         HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD)
    _sig(gdi32.BitBlt, wintypes.BOOL, HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
         HANDLE, ctypes.c_int, ctypes.c_int, wintypes.DWORD)
    _sig(gdi32.GetDIBits, ctypes.c_int, HANDLE, HANDLE, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
         ctypes.c_void_p, wintypes.UINT)
    _sig(kernel32.OpenProcess, HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _sig(kernel32.CloseHandle, wintypes.BOOL, HANDLE)
    _sig(kernel32.QueryFullProcessImageNameW, wintypes.BOOL, HANDLE, wintypes.DWORD, wintypes.LPWSTR,
         ctypes.POINTER(wintypes.DWORD))

SRCCOPY = 0x00CC0020
HALFTONE = 4
PW_CLIENTONLY = 0x1
PW_RENDERFULLCONTENT = 0x2
GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080


_METHOD: dict[int, str] = {}  # hwnd -> "print" once PrintWindow is known to work


class _BIH(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
    ]


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    process: str  # exe file name, e.g. "mGBA.exe"

    def to_ui(self) -> dict:
        return {"hwnd": self.hwnd, "title": self.title, "process": self.process}


def _process_name(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
        return ""
    finally:
        kernel32.CloseHandle(handle)


def window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def list_windows(exclude_pid: int | None = None) -> list[WindowInfo]:
    """Top-level windows a person would recognise: visible, titled, not tool windows."""
    if not SUPPORTED:
        return []
    found: list[WindowInfo] = []
    own = exclude_pid if exclude_pid is not None else os.getpid()

    def visit(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER):
                return True
            if user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
                return True
            cloaked = ctypes.c_int(0)  # hidden UWP/background windows
            ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if cloaked.value:
                return True
            title = window_title(hwnd).strip()
            if not title:
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == own:
                return True
            rect = wintypes.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(rect))
            if rect.right < 120 or rect.bottom < 80:
                return True
            found.append(WindowInfo(int(hwnd), title, _process_name(hwnd)))
        except Exception:
            pass
        return True

    user32.EnumWindows(WNDENUMPROC(visit), 0)
    return found


def window_state(hwnd: int) -> str:
    """'ok', 'gone' or 'minimized'."""
    if not SUPPORTED or not hwnd or not user32.IsWindow(hwnd):
        return "gone"
    if user32.IsIconic(hwnd):
        return "minimized"
    return "ok"


def client_size(hwnd: int) -> tuple[int, int]:
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    return rect.right, rect.bottom


class Grab:
    """One picture of a window's client area, held in a GDI bitmap so we can
    scale any part of it down cheaply. Use as a context manager."""

    def __init__(self, hwnd: int) -> None:
        self.hwnd = hwnd
        self.width, self.height = client_size(hwnd)
        if self.width <= 0 or self.height <= 0:
            raise OSError("window has no picture (minimized?)")
        # Only memory DCs are kept: any thread can use them. A screen DC from
        # GetDC belongs to its thread and stops working when that thread ends
        # (the setup screen's calls each come on a new thread).
        screen = user32.GetDC(None)
        try:
            self.dc = gdi32.CreateCompatibleDC(screen)
            self._bmp = gdi32.CreateCompatibleBitmap(screen, self.width, self.height)
        finally:
            user32.ReleaseDC(None, screen)
        if not self.dc or not self._bmp:
            if self.dc:
                gdi32.DeleteDC(self.dc)
            raise OSError("couldn't make a picture of that size")
        self._old = gdi32.SelectObject(self.dc, self._bmp)
        # A game can be black for real (fades, caves), so the method that works
        # for a window is decided once and then kept.
        # Once PrintWindow has shown a real picture for a window, it's trusted.
        # Until then a black result may mean it can't read this window, so
        # that frame is copied from the screen instead (needs it uncovered).
        ok = user32.PrintWindow(hwnd, self.dc, PW_CLIENTONLY | PW_RENDERFULLCONTENT)
        if _METHOD.get(hwnd) == "print":
            return
        if ok and not self._looks_black():
            _METHOD[hwnd] = "print"
            return
        self._from_screen()

    def _from_screen(self) -> None:
        pt = wintypes.POINT(0, 0)
        user32.ClientToScreen(self.hwnd, ctypes.byref(pt))
        screen = user32.GetDC(None)
        try:
            gdi32.BitBlt(self.dc, 0, 0, self.width, self.height, screen, pt.x, pt.y, SRCCOPY)
        finally:
            user32.ReleaseDC(None, screen)

    def _looks_black(self) -> bool:
        data = self.scaled(0.0, 0.0, 1.0, 1.0, 16, 16)
        return max(data) < 8

    def scaled(self, x: float, y: float, w: float, h: float, out_w: int, out_h: int) -> bytes:
        """The area (x, y, w, h in 0..1 of the client) scaled to out_w x out_h, as RGB bytes."""
        sx, sy = int(round(x * self.width)), int(round(y * self.height))
        sw, sh = max(1, int(round(w * self.width))), max(1, int(round(h * self.height)))
        # Compatible with our own memory DC (same 32-bit format), not the screen.
        dst = gdi32.CreateCompatibleDC(self.dc)
        bmp = gdi32.CreateCompatibleBitmap(self.dc, out_w, out_h)
        if not dst or not bmp:
            if bmp:
                gdi32.DeleteObject(bmp)
            if dst:
                gdi32.DeleteDC(dst)
            raise OSError("couldn't read the picture")
        old = gdi32.SelectObject(dst, bmp)
        try:
            gdi32.SetStretchBltMode(dst, HALFTONE)
            gdi32.SetBrushOrgEx(dst, 0, 0, None)
            gdi32.StretchBlt(dst, 0, 0, out_w, out_h, self.dc, sx, sy, sw, sh, SRCCOPY)
            bih = _BIH(ctypes.sizeof(_BIH), out_w, -out_h, 1, 32, 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(out_w * out_h * 4)
            lines = gdi32.GetDIBits(dst, bmp, 0, out_h, buf, ctypes.byref(bih), 0)
        finally:
            gdi32.SelectObject(dst, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(dst)
        if lines != out_h:
            raise OSError("couldn't read the picture")
        raw = buf.raw
        out = bytearray(out_w * out_h * 3)
        out[0::3] = raw[2::4]
        out[1::3] = raw[1::4]
        out[2::3] = raw[0::4]
        return bytes(out)

    def close(self) -> None:
        gdi32.SelectObject(self.dc, self._old)
        gdi32.DeleteObject(self._bmp)
        gdi32.DeleteDC(self.dc)

    def __enter__(self) -> "Grab":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


def bmp_bytes(rgb: bytes, width: int, height: int) -> bytes:
    """A 24-bit BMP file from RGB bytes (the page shows it as an image)."""
    row = (width * 3 + 3) & ~3
    pixels = bytearray()
    for y in range(height - 1, -1, -1):
        line = bytearray(rgb[y * width * 3:(y + 1) * width * 3])
        line[0::3], line[2::3] = line[2::3], line[0::3]
        pixels += line + b"\0" * (row - width * 3)
    header = struct.pack("<2sIHHI", b"BM", 54 + len(pixels), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, len(pixels), 2835, 2835, 0, 0)
    return header + info + bytes(pixels)


def snapshot(hwnd: int, max_width: int = 560) -> tuple[bytes, int, int]:
    """A picture of the whole window for the setup screen: (BMP bytes, width, height)."""
    with Grab(hwnd) as grab:
        scale = min(1.0, max_width / grab.width)
        w, h = max(1, int(grab.width * scale)), max(1, int(grab.height * scale))
        return bmp_bytes(grab.scaled(0, 0, 1, 1, w, h), w, h), w, h


def sample(hwnd: int, area: tuple[float, float, float, float], size: tuple[int, int]) -> bytes:
    with Grab(hwnd) as grab:
        return grab.scaled(*area, *size)


def sample_many(hwnd: int, areas: list, size: tuple[int, int], full: bool = False):
    """Several areas from the same picture of the window, and with full=True
    also the whole picture at its own size: (samples, rgb or None, width, height)."""
    with Grab(hwnd) as grab:
        samples = [grab.scaled(*area, *size) for area in areas]
        if not full:
            return samples
        return samples, grab.scaled(0, 0, 1, 1, grab.width, grab.height), grab.width, grab.height
