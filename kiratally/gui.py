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
import time
import webbrowser
from urllib.parse import urlencode

import webview

from . import APP_VERSION, ISSUES_URL, capture, hotkeys
from .autocount import SAMPLE_H, SAMPLE_W, Detector, Trigger, pick_window, similarity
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
        self._trigger = Trigger.from_dict(self._state.auto)
        self._watcher = AutoWatcher(self)
        self._setup_grab: capture.Grab | None = None
        self._setup_window: capture.WindowInfo | None = None
        self._setup_reference = b""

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
            "auto": self._auto_ui(),
            "auto_supported": capture.SUPPORTED,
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

    # ------------------------------------------------------------ auto-count

    def _auto_ui(self) -> dict:
        t = self._trigger
        return {"ready": t.ready, "enabled": t.enabled, "title": t.title, "process": t.process,
                "threshold": t.threshold, "area": list(t.area)}

    def _save_trigger(self) -> None:
        with self._lock:
            self._state.auto = self._trigger.to_dict()
            self._save()

    def auto_windows(self) -> list[dict]:
        own = self._hwnd
        return [w.to_ui() for w in capture.list_windows() if w.hwnd != own]

    def auto_begin(self) -> dict:
        """The setup screen opened: stop watching until it closes."""
        self._watcher.paused = True
        windows = self.auto_windows()
        current = pick_window([capture.WindowInfo(**w) for w in windows], self._trigger) if self._trigger.ready else None
        return {"windows": windows, "current": current.hwnd if current else None, "auto": self._auto_ui()}

    def auto_snapshot(self, hwnd: int) -> dict:
        """Picture of the chosen window. The same picture is kept to take the
        reference from, so it matches what live sampling will see."""
        self._drop_setup_grab()
        hwnd = int(hwnd)
        state = capture.window_state(hwnd)
        if state != "ok":
            return {"ok": False, "error": "That window is minimized." if state == "minimized" else "That window is gone."}
        try:
            grab = capture.Grab(hwnd)
            scale = min(1.0, 560 / grab.width)
            w, h = max(1, int(grab.width * scale)), max(1, int(grab.height * scale))
            bmp = capture.bmp_bytes(grab.scaled(0, 0, 1, 1, w, h), w, h)
        except OSError as exc:
            return {"ok": False, "error": f"Couldn't read that window: {exc}"}
        self._setup_grab = grab
        self._setup_window = next((w for w in capture.list_windows() if w.hwnd == hwnd), None) or capture.WindowInfo(hwnd, capture.window_title(hwnd), "")
        return {"ok": True, "image": "data:image/bmp;base64," + base64.b64encode(bmp).decode("ascii"), "width": w, "height": h}

    def auto_test(self, area: list[float]) -> dict:
        """How the chosen area looks now, compared with the snapshot."""
        grab, win = self._setup_grab, self._setup_window
        if grab is None or win is None:
            return {"ok": False}
        area_t = _area(area)
        reference = grab.scaled(*area_t, SAMPLE_W, SAMPLE_H)
        try:
            live = capture.sample(win.hwnd, area_t, (SAMPLE_W, SAMPLE_H))
        except OSError:
            return {"ok": False}
        return {"ok": True, "match": round(similarity(reference, live) * 100)}

    def auto_save(self, area: list[float], threshold: int) -> dict:
        grab, win = self._setup_grab, self._setup_window
        if grab is None or win is None:
            return {"ok": False, "error": "Take a snapshot first."}
        area_t = _area(area)
        if area_t[2] < 0.01 or area_t[3] < 0.01:
            return {"ok": False, "error": "Drag a box over the part to watch."}
        self._trigger = Trigger(
            process=win.process, title=win.title, area=area_t,
            reference=grab.scaled(*area_t, SAMPLE_W, SAMPLE_H),
            threshold=min(99, max(50, int(threshold))), enabled=True,
        )
        self._save_trigger()
        self._drop_setup_grab()
        self._watcher.restart()
        return {"ok": True, "auto": self._auto_ui()}

    def auto_end(self) -> dict:
        """Setup closed without saving."""
        self._drop_setup_grab()
        self._watcher.paused = False
        return self._auto_ui()

    def auto_enable(self, enabled: bool) -> dict:
        if self._trigger.ready:
            self._trigger.enabled = bool(enabled)
            self._save_trigger()
            self._watcher.restart()
        return self._auto_ui()

    def auto_set_threshold(self, threshold: int) -> dict:
        self._trigger.threshold = min(99, max(50, int(threshold)))
        self._save_trigger()
        self._watcher.detector.threshold = self._trigger.threshold / 100
        return self._auto_ui()

    def _drop_setup_grab(self) -> None:
        if self._setup_grab is not None:
            self._setup_grab.close()
            self._setup_grab = None

    def _on_auto_count(self) -> None:
        result = self._change(+1)
        self._push(f"KT.onCount({json.dumps(result)}, true)")

    def report_bug(self) -> None:
        """Open a pre-filled GitHub issue in the browser. Nothing is sent from
        here: the person reads the text, edits it and submits it themselves."""
        hotkey = self._hotkey_ui()
        details = "\n".join([
            f"- KiraTally {APP_VERSION}",
            f"- {platform.system()} {platform.release()} ({platform.version()})",
            f"- Hotkey: {hotkey['text'] if hotkey else 'none'}",
            f"- Auto-count: {self._trigger.process or '-'} ({'on' if self._trigger.enabled else 'off'}, {self._trigger.threshold}%)",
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
        self._watcher.start()

    def _close(self) -> None:
        self._listener.stop()
        self._watcher.stop()
        self.cancel_capture()
        with self._lock:
            self._save()


def _area(area) -> tuple[float, float, float, float]:
    x, y, w, h = (min(1.0, max(0.0, float(v))) for v in list(area)[:4])
    return x, y, min(w, 1.0 - x), min(h, 1.0 - y)


class AutoWatcher:
    """Looks at the game window ~10 times a second and counts each time the
    saved screen appears. Tells the page what it sees a few times a second."""

    INTERVAL = 0.1
    STATUS_EVERY = 0.3
    FIND_EVERY = 2.0

    def __init__(self, api: Api) -> None:
        self.api = api
        self.detector = Detector()
        self.paused = False
        self._running = False
        self._hwnd = 0
        self._title = ""
        self._next_find = 0.0
        self._next_status = 0.0
        self._last_status = None

    def start(self) -> None:
        if self._running or not capture.SUPPORTED:
            return
        self._running = True
        threading.Thread(target=self._loop, name="kiratally-autocount", daemon=True).start()

    def stop(self) -> None:
        self._running = False

    def restart(self) -> None:
        """New or re-enabled trigger: find the window again and start disarmed."""
        self.detector = Detector(threshold=self.api._trigger.threshold / 100)
        self._hwnd = 0
        self._next_find = 0.0
        self.paused = False

    def _status(self, now: float, status: dict, force: bool = False) -> None:
        if not force and now < self._next_status:
            return
        self._next_status = now + self.STATUS_EVERY
        self._last_status = status
        self.api._push(f"KT.onAuto({json.dumps(status)})")

    def _find(self, now: float, trigger: Trigger) -> None:
        if self._hwnd and capture.window_state(self._hwnd) != "gone":
            return
        if now < self._next_find:
            return
        self._next_find = now + self.FIND_EVERY
        win = pick_window(capture.list_windows(), trigger)
        self._hwnd, self._title = (win.hwnd, win.title) if win else (0, "")

    def _loop(self) -> None:
        while self._running:
            started = time.monotonic()
            try:
                self._tick(started)
            except Exception:
                pass
            time.sleep(max(0.01, self.INTERVAL - (time.monotonic() - started)))

    def _tick(self, now: float) -> None:
        trigger = self.api._trigger
        if self.paused or not trigger.enabled or not trigger.ready:
            if self._last_status is None or self._last_status.get("state") != "off":
                self._status(now, {"state": "off"}, force=True)
            return
        self._find(now, trigger)
        if not self._hwnd:
            self.detector.reset()
            self._status(now, {"state": "no-window", "title": trigger.title})
            return
        state = capture.window_state(self._hwnd)
        if state != "ok":
            self.detector.reset()
            self._status(now, {"state": state, "title": self._title})
            return
        try:
            live = capture.sample(self._hwnd, trigger.area, (SAMPLE_W, SAMPLE_H))
        except OSError:
            self.detector.reset()
            self._status(now, {"state": "minimized", "title": self._title})
            return
        score = similarity(trigger.reference, live)
        counted = self.detector.update(now, score)
        if counted:
            self.api._on_auto_count()
        self._status(now, {"state": "watching", "title": self._title, "match": round(score * 100),
                           "armed": self.detector.armed, "counted": counted}, force=counted)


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
