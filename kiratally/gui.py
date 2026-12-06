"""KiraTally desktop window.

The interface is HTML/CSS/JS (assets/ui/index.html) shown in a native window
through pywebview, which uses the Edge WebView2 runtime built into Windows
10/11. This file is the bridge: the page calls Api methods, and the hotkey
thread pushes new counts to the page.
"""
from __future__ import annotations

import base64
import ctypes
import json
import platform
import sys
import threading
import webbrowser
from urllib.parse import urlencode

import webview

from . import APP_VERSION, ISSUES_URL, hotkeys
from .core import Binding, Pokedex, State, Store, parse_binding, resource_path

WINDOW_BG = {"light": "#FFFFFF", "dark": "#141417"}


def _data_uri(path) -> str:
    try:
        return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    except (OSError, AttributeError):
        return ""


class Api:
    """Methods the page calls through window.pywebview.api."""

    def __init__(self) -> None:
        self._window: webview.Window | None = None
        self._hwnd = 0
        self._lock = threading.RLock()
        self._store = Store()
        self._state: State = self._store.load()
        self._dex = Pokedex.load()
        self._before_reset: int | None = None
        self._session = 0
        self._typing = False
        self._capture: hotkeys.Capture | None = None
        self._listener = hotkeys.Listener(self._on_hotkey, self._should_ignore)
        try:
            self._listener.binding = parse_binding(self._state.hotkey)
        except ValueError:
            self._listener.binding = None
        if self._dex.get(self._state.hunt.dex) is None:
            self._state.hunt.dex = 1

    # ------------------------------------------------------------ helpers

    def _hunt_ui(self) -> dict:
        hunt = self._state.hunt
        mon = self._dex.get(hunt.dex)
        return {
            "dex": hunt.dex,
            "name": mon.name if mon else f"#{hunt.dex}",
            "count": hunt.count,
            "session": self._session,
            "started": hunt.started,
            "sprite": _data_uri(self._dex.sprite_path(hunt.dex)),
        }

    def _hotkey_ui(self) -> dict | None:
        binding = self._listener.binding
        return binding.to_ui() if binding else None

    def _save(self) -> None:
        self._store.save(self._state)

    def _push(self, js: str) -> None:
        if self._window is not None:
            try:
                self._window.evaluate_js(js)
            except Exception:
                pass

    def _change(self, delta: int) -> dict:
        with self._lock:
            hunt = self._state.hunt
            new = max(0, hunt.count + int(delta))
            self._session += new - hunt.count
            hunt.count = new
            self._before_reset = None
            self._save()
            return {"count": hunt.count, "session": self._session}

    def _on_hotkey(self) -> None:
        result = self._change(+1)
        self._push(f"KT.onCount({json.dumps(result)}, true)")

    def _should_ignore(self, binding: Binding) -> bool:
        # Typing in our own search box shouldn't count a keyboard hotkey.
        if binding.kind != "keyboard" or not self._typing:
            return False
        return not self._hwnd or hotkeys.foreground_window() == self._hwnd

    # ------------------------------------------------------------ page API

    def get_state(self) -> dict:
        return {
            "version": APP_VERSION,
            "theme": self._state.theme,
            "on_top": self._state.on_top,
            "logo": _data_uri(resource_path("logo.png")),
            "pokedex": [{"dex": p.dex, "name": p.name} for p in self._dex.entries],
            "hunt": self._hunt_ui(),
            "hotkey": self._hotkey_ui(),
            "hotkeys_supported": hotkeys.SUPPORTED,
        }

    def sprites(self, dexes: list[int]) -> dict:
        """Small sprites for the search list, as data URIs keyed by Dex number."""
        out = {}
        for dex in list(dexes)[:80]:
            uri = _data_uri(self._dex.sprite_path(int(dex)))
            if uri:
                out[str(int(dex))] = uri
        return out

    def set_pokemon(self, dex: int) -> dict:
        with self._lock:
            if self._dex.get(int(dex)) is not None:
                self._state.hunt.dex = int(dex)
                self._save()
            return self._hunt_ui()

    def add(self, delta: int) -> dict:
        return self._change(int(delta))

    def reset(self) -> dict:
        with self._lock:
            hunt = self._state.hunt
            self._before_reset = hunt.count
            hunt.count = 0
            self._session = 0
            self._save()
            return {"count": 0, "session": 0, "previous": self._before_reset}

    def undo_reset(self) -> dict:
        with self._lock:
            if self._before_reset is not None:
                self._state.hunt.count = self._before_reset
                self._before_reset = None
                self._save()
            return {"count": self._state.hunt.count, "session": self._session}

    def capture_hotkey(self) -> dict:
        """Blocks until a key/button combo is pressed and released."""
        if not hotkeys.SUPPORTED:
            return {"ok": False, "error": "Global hotkeys need Windows."}
        capture = hotkeys.Capture()
        self._capture = capture
        self._listener.paused = True
        try:
            binding = capture.run()
        finally:
            self._listener.paused = False
            self._capture = None
        if binding is None:
            return {"ok": False, "hotkey": self._hotkey_ui()}
        with self._lock:
            self._listener.binding = binding
            self._state.hotkey = binding.text
            self._save()
        return {"ok": True, "hotkey": binding.to_ui()}

    def cancel_capture(self) -> None:
        capture = self._capture
        if capture is not None:
            capture.cancel()

    def clear_hotkey(self) -> None:
        with self._lock:
            self._listener.binding = None
            self._state.hotkey = ""
            self._save()

    def set_typing(self, typing: bool) -> None:
        self._typing = bool(typing)

    def set_theme(self, theme: str) -> None:
        if theme in WINDOW_BG:
            with self._lock:
                self._state.theme = theme
                self._save()
            apply_title_bar(self._window, theme)

    def set_on_top(self, on_top: bool) -> bool:
        with self._lock:
            self._state.on_top = bool(on_top)
            self._save()
        if self._window is not None:
            self._window.on_top = self._state.on_top
        return self._state.on_top

    def report_bug(self) -> None:
        """Open a pre-filled GitHub issue in the browser. Nothing is sent from
        here: the person reads the text, edits it and submits it themselves."""
        hotkey = self._hotkey_ui()
        details = "\n".join([
            f"- KiraTally {APP_VERSION}",
            f"- {platform.system()} {platform.release()} ({platform.version()})",
            f"- Hotkey: {hotkey['text'] if hotkey else 'none'}",
        ])
        body = (
            "**What happened?**\n\n\n"
            "**What did you expect?**\n\n\n"
            "**Steps to reproduce**\n1. \n\n"
            "---\n" + details + "\n"
        )
        webbrowser.open(ISSUES_URL + "?" + urlencode({"title": "Bug: ", "body": body, "labels": "bug"}))

    # ------------------------------------------------------------ lifecycle

    def _attach(self, window: webview.Window) -> None:
        self._window = window
        if sys.platform == "win32":
            try:
                self._hwnd = int(window.native.Handle.ToInt32())
            except Exception:
                self._hwnd = 0
        apply_title_bar(window, self._state.theme or "dark")  # dark is the default page theme
        self._listener.start()

    def _close(self) -> None:
        self._listener.stop()
        self.cancel_capture()
        with self._lock:
            self._save()


def apply_title_bar(window: webview.Window | None, theme: str) -> None:
    """Match the Windows title bar to the page theme (Windows 10 20H1+ / 11)."""
    if window is None or sys.platform != "win32":
        return
    try:
        hwnd = window.native.Handle.ToInt32()
        dark = ctypes.c_int(1 if theme == "dark" else 0)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new, old)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(dark), ctypes.sizeof(dark)) == 0:
                break
        bg = WINDOW_BG[theme]
        caption = ctypes.c_int(int(bg[5:7] + bg[3:5] + bg[1:3], 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except Exception:
        pass


def main() -> int:
    api = Api()
    theme = api._state.theme or "dark"
    window = webview.create_window(
        "KiraTally",
        url=str(resource_path("ui", "index.html")),
        js_api=api,
        width=900,
        height=420,
        min_size=(780, 380),
        on_top=api._state.on_top,
        background_color=WINDOW_BG[theme],
    )
    window.events.loaded += lambda: api._attach(window)
    window.events.closing += api._close
    webview.start(private_mode=True)
    return 0
