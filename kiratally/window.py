"""Window shape on Windows: keep the client area 16:9 while resizing, and
resize smoothly (for focus mode).

pywebview has no aspect-ratio option, so the native window is subclassed and
WM_SIZING (sent while the person drags an edge) is adjusted in place. The
page itself is drawn at a fixed design size and scaled to fit, so a 16:9
window always shows the same layout, just bigger or smaller.
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes

SUPPORTED = sys.platform == "win32"
RATIO = 16 / 9

WM_SIZING = 0x0214
WMSZ_LEFT, WMSZ_RIGHT, WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT, WMSZ_BOTTOM, WMSZ_BOTTOMLEFT, WMSZ_BOTTOMRIGHT = range(1, 9)
SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x0002, 0x0004, 0x0010

if SUPPORTED:
    user32 = ctypes.WinDLL("user32")
    comctl32 = ctypes.WinDLL("comctl32")
    LRESULT = ctypes.c_ssize_t
    SUBCLASSPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                                      ctypes.c_size_t, ctypes.c_size_t)
    comctl32.SetWindowSubclass.argtypes = [wintypes.HWND, SUBCLASSPROC, ctypes.c_size_t, ctypes.c_size_t]
    comctl32.SetWindowSubclass.restype = wintypes.BOOL
    comctl32.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    comctl32.DefSubclassProc.restype = LRESULT
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    user32.GetDpiForWindow.restype = wintypes.UINT


def fit_rect(edge: int, rect: tuple[int, int, int, int], frame: tuple[int, int], min_client_w: int) -> tuple[int, int, int, int]:
    """Adjust a window rect being dragged by `edge` so its client area is 16:9
    and at least min_client_w wide. Pure, so it can be tested anywhere."""
    left, top, right, bottom = rect
    fw, fh = frame
    cw, ch = right - left - fw, bottom - top - fh
    if edge in (WMSZ_TOP, WMSZ_BOTTOM):
        cw = round(ch * RATIO)
    cw = max(min_client_w, cw)
    ch = round(cw / RATIO)
    if edge in (WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT):
        top = bottom - ch - fh
    else:
        bottom = top + ch + fh
    if edge in (WMSZ_LEFT, WMSZ_TOPLEFT, WMSZ_BOTTOMLEFT):
        left = right - cw - fw
    else:
        right = left + cw + fw
    return left, top, right, bottom


class Shape:
    """Owns the native window's size. Design sizes are in 96-dpi pixels."""

    def __init__(self) -> None:
        self.hwnd = 0
        self.min_width = 640  # client width, design pixels
        self._proc = None
        self._anim = 0

    def scale(self) -> float:
        return (user32.GetDpiForWindow(self.hwnd) or 96) / 96 if self.hwnd else 1.0

    def _frame(self) -> tuple[int, int]:
        wr, cr = wintypes.RECT(), wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(wr))
        user32.GetClientRect(self.hwnd, ctypes.byref(cr))
        return (wr.right - wr.left) - cr.right, (wr.bottom - wr.top) - cr.bottom

    def client_width(self) -> int:
        """Current client width in design pixels."""
        cr = wintypes.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(cr))
        return round(cr.right / self.scale())

    def install(self, window) -> None:
        """Hook the window. Must run on its UI thread, so it's posted there."""
        if not SUPPORTED:
            return
        try:
            from System import Action  # pythonnet, loaded by pywebview's WinForms backend

            form = window.native
            self.hwnd = int(form.Handle.ToInt32())

            def on_ui_thread():
                form.MaximizeBox = False  # a maximized window can't keep 16:9
                self._proc = SUBCLASSPROC(self._wndproc)
                comctl32.SetWindowSubclass(self.hwnd, self._proc, 1, 0)

            form.Invoke(Action(on_ui_thread))
        except Exception:
            self.hwnd = self.hwnd or 0

    def _wndproc(self, hwnd, msg, wparam, lparam, _id, _data):
        if msg == WM_SIZING:
            try:
                r = wintypes.RECT.from_address(lparam)
                r.left, r.top, r.right, r.bottom = fit_rect(
                    int(wparam), (r.left, r.top, r.right, r.bottom), self._frame(), round(self.min_width * self.scale()))
                return 1
            except Exception:
                pass
        return comctl32.DefSubclassProc(hwnd, msg, wparam, lparam)

    def resize(self, width: int, animate: bool = True) -> None:
        """Set the client area to width x width*9/16 (design pixels), keeping
        the window's top-left corner where it is."""
        if not self.hwnd:
            return
        s = self.scale()
        fw, fh = self._frame()
        cw = round(width * s)
        target = (cw + fw, round(cw / RATIO) + fh)
        wr = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(wr))
        start = (wr.right - wr.left, wr.bottom - wr.top)
        self._anim += 1
        token = self._anim
        flags = SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE

        def run():
            steps = 12 if animate else 1
            for i in range(1, steps + 1):
                if token != self._anim:
                    return
                t = i / steps
                e = 1 - (1 - t) ** 3  # ease-out
                w = round(start[0] + (target[0] - start[0]) * e)
                h = round(start[1] + (target[1] - start[1]) * e)
                user32.SetWindowPos(self.hwnd, None, 0, 0, w, h, flags)
                if steps > 1:
                    time.sleep(0.014)

        threading.Thread(target=run, daemon=True).start()
