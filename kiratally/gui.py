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
from .shiny import Palettes, colours, judge, present
from .window import Shape
from .autocount import MIN_CONTRAST, SAMPLE_H, SAMPLE_W, Detector, Trigger, contrast, pick_window, shifted_similarity, similarity
from .core import SPRITE_STYLES, Binding, Find, Hunt, Pokedex, State, Store, parse_binding, resource_path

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
        self._palettes = Palettes.load()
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
        self._grab_lock = threading.Lock()  # one thread at a time on the snapshot's GDI bitmap
        self._last_count = 0.0
        self._session_started = 0.0
        self._shape = Shape()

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
            "odds": hunt.odds,
            "seconds": round(hunt.seconds),
            "session_seconds": round(time.monotonic() - self._session_started) if self._session_started else 0,
            "sprite": _data_uri(self._dex.sprite_path(hunt.dex, self._state.sprite_style)),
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
            if delta > 0:
                now = time.monotonic()
                if self._last_count:
                    hunt.add_time(now - self._last_count)
                if not self._session_started:
                    self._session_started = now
                self._last_count = now
            self._before_reset = None
            self._save()
            return self._count_ui()

    def _count_ui(self) -> dict:
        hunt = self._state.hunt
        return {
            "count": hunt.count,
            "session": self._session,
            "seconds": round(hunt.seconds),
            "session_seconds": round(time.monotonic() - self._session_started) if self._session_started else 0,
        }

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
            "focus": self._state.focus,
            "sprite_style": self._state.sprite_style,
            "finds": len(self._state.finds),
        }

    def sprites(self, dexes: list[int]) -> dict:
        """Small sprites for the search list, as data URIs keyed by Dex number."""
        out = {}
        for dex in list(dexes)[:80]:
            uri = _data_uri(self._dex.sprite_path(int(dex), self._state.sprite_style))
            if uri:
                out[str(int(dex))] = uri
        return out

    def set_sprite_style(self, style: str) -> dict:
        """auto (each Pokemon's own era), gen3 (Emerald), gen4 (Platinum) or gen5 (Black/White)."""
        with self._lock:
            if style in SPRITE_STYLES:
                self._state.sprite_style = style
                self._save()
            return {**self._hunt_ui(), "sprite_style": self._state.sprite_style}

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
            self._session_started = self._last_count = 0.0
            self._save()
            return {**self._count_ui(), "previous": self._before_reset}

    def undo_reset(self) -> dict:
        with self._lock:
            if self._before_reset is not None:
                self._state.hunt.count = self._before_reset
                self._before_reset = None
                self._save()
            return self._count_ui()

    def set_odds(self, odds: int) -> dict:
        with self._lock:
            self._state.hunt.odds = min(1_000_000, max(1, int(odds)))
            self._save()
            return self._hunt_ui()

    def found(self) -> dict:
        """The shiny showed up: remember it and stop auto-counting."""
        with self._lock:
            hunt = self._state.hunt
            self._state.finds.append(Find(dex=hunt.dex, count=hunt.count, seconds=hunt.seconds))
            self._save()
            if self._trigger.enabled:
                self._trigger.enabled = False
                self._save_trigger()
            mon = self._dex.get(hunt.dex)
            return {
                "name": mon.name if mon else f"#{hunt.dex}", "dex": hunt.dex, "count": hunt.count,
                "seconds": round(hunt.seconds), "odds": hunt.odds, "finds": len(self._state.finds),
                "sprite": _data_uri(self._dex.sprite_path(hunt.dex, self._state.sprite_style)), "auto": self._auto_ui(),
            }

    def new_hunt(self) -> dict:
        """Start over from 0 on the same Pokemon (pick another one from the list)."""
        with self._lock:
            old = self._state.hunt
            self._state.hunts[self._state.active] = Hunt(dex=old.dex, odds=old.odds)
            self._session = 0
            self._session_started = self._last_count = 0.0
            self._before_reset = None
            self._save()
            return self._hunt_ui()

    def set_focus(self, focus: bool) -> bool:
        """Switch between the full window and the compact focus window."""
        with self._lock:
            self._remember_width()
            self._state.focus = bool(focus)
            self._save()
        self._shape.min_width = 320 if self._state.focus else 640
        self._shape.resize(self._state.focus_width if self._state.focus else self._state.width)
        return self._state.focus

    def _remember_width(self) -> None:
        if not self._shape.hwnd:
            return
        width = self._shape.client_width()
        if self._state.focus:
            self._state.focus_width = min(1920, max(320, width))
        else:
            self._state.width = min(3840, max(640, width))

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
                "threshold": t.threshold, "area": list(t.area),
                "shiny_check": self._palettes.can_check(self._state.hunt.dex)}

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
            with self._grab_lock:
                grab = capture.Grab(hwnd)
                scale = min(1.0, 560 / grab.width)
                w, h = max(1, int(grab.width * scale)), max(1, int(grab.height * scale))
                rgb = grab.scaled(0, 0, 1, 1, w, h)
                bmp = capture.bmp_bytes(rgb, w, h)
        except OSError as exc:
            return {"ok": False, "error": f"Couldn't read that window: {exc}"}
        self._setup_grab = grab
        warning = ""
        if max(rgb) < 24:
            warning = "This snapshot is black. Wait until the battle is on screen, then take it again."
        self._setup_window = next((w for w in capture.list_windows() if w.hwnd == hwnd), None) or capture.WindowInfo(hwnd, capture.window_title(hwnd), "")
        return {"ok": True, "image": "data:image/bmp;base64," + base64.b64encode(bmp).decode("ascii"), "width": w, "height": h,
                "warning": warning}

    def auto_test(self, area: list[float]) -> dict:
        """How the chosen area looks now, compared with the snapshot."""
        grab, win = self._setup_grab, self._setup_window
        if grab is None or win is None:
            return {"ok": False}
        area_t = _area(area)
        try:
            with self._grab_lock:
                reference = grab.scaled(*area_t, SAMPLE_W, SAMPLE_H)
        except OSError:
            return {"ok": False}
        if contrast(reference) < MIN_CONTRAST:
            return {"ok": True, "match": None, "plain": True}
        try:
            live = capture.sample(win.hwnd, area_t, (SAMPLE_W, SAMPLE_H))
        except OSError:
            return {"ok": False}
        return {"ok": True, "match": round(shifted_similarity(reference, live) * 100)}

    def auto_save(self, area: list[float], threshold: int) -> dict:
        grab, win = self._setup_grab, self._setup_window
        if grab is None or win is None:
            return {"ok": False, "error": "Take a snapshot first."}
        area_t = _area(area)
        if area_t[2] < 0.01 or area_t[3] < 0.01:
            return {"ok": False, "error": "Drag a box over the part to watch."}
        try:
            with self._grab_lock:
                reference = grab.scaled(*area_t, SAMPLE_W, SAMPLE_H)
                scene = grab.scaled(0, 0, 1, 1, SAMPLE_W, SAMPLE_H)
                full = grab.scaled(0, 0, 1, 1, grab.width, grab.height)
        except OSError:
            return {"ok": False, "error": "Couldn't read the snapshot. Take it again."}
        if contrast(reference) < MIN_CONTRAST:
            return {"ok": False, "error": "That box is plain (all one colour) in the snapshot, so it would also match fades and blank screens. "
                                          "Take the snapshot while the battle is showing and box something with detail, like your HP box."}
        self._trigger = Trigger(
            process=win.process, title=win.title, area=area_t, reference=reference,
            threshold=min(99, max(50, int(threshold))), enabled=True,
            scene=scene if contrast(scene) >= MIN_CONTRAST else b"",
            background=tuple(sorted((r << 10) | (g << 5) | b for r, g, b in present(colours(full)))),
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

    def _on_shiny(self) -> None:
        """The watcher saw the hunted Pokemon's shiny colours: stop counting
        and let the person confirm it (nothing is saved as found yet)."""
        with self._lock:
            hunt = self._state.hunt
            if self._trigger.enabled:
                self._trigger.enabled = False
                self._save_trigger()
            mon = self._dex.get(hunt.dex)
            info = {"name": mon.name if mon else f"#{hunt.dex}", "dex": hunt.dex, "count": hunt.count,
                    "sprite": _data_uri(self._dex.sprite_path(hunt.dex, self._state.sprite_style)),
                    "auto": self._auto_ui()}
        self._push(f"KT.shinySpotted({json.dumps(info)})")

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
        self._shape.install(window)
        self._shape.min_width = 320 if self._state.focus else 640
        self._shape.resize(self._state.focus_width if self._state.focus else self._state.width, animate=False)
        self._listener.start()
        self._watcher.start()

    def _close(self) -> None:
        self._listener.stop()
        self._watcher.stop()
        self.cancel_capture()
        with self._lock:
            self._remember_width()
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
    SPECIES_EVERY = 0.5  # full-frame colour check for the hunted Pokemon
    SPECIES_HOLD = 0.7  # a sighting counts as "showing" this long
    BATTLE_SCENE = 0.35  # whole window at least this close to the snapshot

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
        self._next_species = 0.0
        self._species = "absent"
        self._species_until = 0.0
        self._shiny_hits = 0
        self._shiny_fired = False
        self._looks_dex = 0
        self._looks: list = []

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
        self._shiny_hits = 0
        self._shiny_fired = True  # quiet until the current battle has been left
        self._species_until = 0.0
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
        dex = self.api._state.hunt.dex
        if dex != self._looks_dex:
            self._looks_dex, self._looks = dex, self.api._palettes.looks(dex)
            self._shiny_hits = 0
        want_frame = bool(self._looks) and now >= self._next_species
        try:
            got = capture.sample_many(self._hwnd, [trigger.area, (0, 0, 1, 1)], (SAMPLE_W, SAMPLE_H), full=want_frame)
        except OSError:
            self.detector.reset()
            self._status(now, {"state": "minimized", "title": self._title})
            return
        (live, whole), frame = (got[0], got[1]) if want_frame else (got, None)
        score = shifted_similarity(trigger.reference, live)
        scene = similarity(trigger.scene, whole) if trigger.scene else None
        if frame is not None:
            self._next_species = now + self.SPECIES_EVERY
            self._check_species(now, frame, score, scene, trigger)
        # The hunted Pokemon on screen is an appearance too (e.g. a starter
        # that comes out before your HP box slides in).
        showing = max(score, 1.0 if now < self._species_until else 0.0)
        counted = self.detector.update(now, showing, scene)
        if self.detector.armed:
            self._shiny_fired = False
        if counted:
            self.api._on_auto_count()
        if self._shiny_hits >= 2 and not self._shiny_fired:
            self._shiny_fired = True
            self.api._on_shiny()
        self._status(now, {"state": "watching", "title": self._title, "match": round(score * 100),
                           "armed": self.detector.armed, "leaving": self.detector.waiting_to_leave,
                           "species": self._species if now < self._species_until else "absent",
                           "counted": counted}, force=counted)

    def _check_species(self, now: float, frame: bytes, score: float, scene, trigger: Trigger) -> None:
        in_battle = score >= self.detector.threshold or scene is None or scene >= self.BATTLE_SCENE
        if not in_battle:
            self._species, self._shiny_hits = "absent", 0
            return
        background = frozenset(((c >> 10), (c >> 5) & 31, c & 31) for c in trigger.background)
        verdict = judge(present(colours(frame)), self._looks, background)
        self._species = verdict.state
        if verdict.state != "absent":
            self._species_until = now + self.SPECIES_HOLD
        self._shiny_hits = self._shiny_hits + 1 if verdict.state == "shiny" else 0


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
        width=(api._state.focus_width if api._state.focus else api._state.width) + 16,
        height=round((api._state.focus_width if api._state.focus else api._state.width) * 9 / 16) + 39,
        min_size=(320, 220),
        on_top=api._state.on_top,
        background_color=WINDOW_BG[theme],
    )
    window.events.loaded += lambda: api._attach(window)
    window.events.closing += api._close
    webview.start(private_mode=True)
    return 0
