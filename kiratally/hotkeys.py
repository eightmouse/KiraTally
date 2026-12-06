"""Global hotkeys on Windows: keyboard through GetAsyncKeyState, controllers
through XInput. Both are polled, so they work while a game or emulator has
focus and need no hooks, drivers or extra packages.

On other systems everything here reports "not supported" and does nothing.
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time
from typing import Callable

from .core import KEYBOARD_VKS, PAD_BITS, Binding, binding_from_pad_mask, keyboard_binding

SUPPORTED = sys.platform == "win32"
POLL_SECONDS = 0.015
TRIGGER_THRESHOLD = 128


class _Gamepad(ctypes.Structure):
    _fields_ = [
        ("wButtons", ctypes.c_ushort),
        ("bLeftTrigger", ctypes.c_ubyte),
        ("bRightTrigger", ctypes.c_ubyte),
        ("sThumbLX", ctypes.c_short),
        ("sThumbLY", ctypes.c_short),
        ("sThumbRX", ctypes.c_short),
        ("sThumbRY", ctypes.c_short),
    ]


class _State(ctypes.Structure):
    _fields_ = [("dwPacketNumber", ctypes.c_uint), ("Gamepad", _Gamepad)]


def _load_xinput():
    if not SUPPORTED:
        return None
    for name in ("xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll"):
        try:
            fn = ctypes.WinDLL(name).XInputGetState
            fn.argtypes = [ctypes.c_uint, ctypes.POINTER(_State)]
            fn.restype = ctypes.c_uint
            return fn
        except (OSError, AttributeError):
            continue
    return None


_XINPUT = _load_xinput()
_user32 = ctypes.windll.user32 if SUPPORTED else None


def _vk_down(vk: int) -> bool:
    return bool(_user32.GetAsyncKeyState(vk) & 0x8000)


def pressed_keys() -> list[str]:
    """Keyboard tokens held right now."""
    if not SUPPORTED:
        return []
    return [token for token, vks in KEYBOARD_VKS.items() if any(_vk_down(vk) for vk in vks)]


def pad_states() -> list[int]:
    """One 32-bit state per connected controller (buttons + trigger bits)."""
    if _XINPUT is None:
        return []
    states = []
    for user in range(4):
        state = _State()
        if _XINPUT(user, ctypes.byref(state)) == 0:
            pad = state.Gamepad
            bits = pad.wButtons
            if pad.bLeftTrigger >= TRIGGER_THRESHOLD:
                bits |= PAD_BITS["lt"]
            if pad.bRightTrigger >= TRIGGER_THRESHOLD:
                bits |= PAD_BITS["rt"]
            states.append(bits)
    return states


def is_active(binding: Binding | None) -> bool:
    if binding is None or not SUPPORTED:
        return False
    if binding.kind == "keyboard":
        return all(any(_vk_down(vk) for vk in group) for group in binding.vk_groups)
    return any(bits & binding.pad_mask == binding.pad_mask for bits in pad_states())


def foreground_window() -> int:
    return int(_user32.GetForegroundWindow() or 0) if SUPPORTED else 0


class Listener:
    """Calls on_press once each time the binding goes from released to held."""

    def __init__(self, on_press: Callable[[], None], should_ignore: Callable[[Binding], bool]) -> None:
        self.binding: Binding | None = None
        self.paused = False
        self._on_press = on_press
        self._should_ignore = should_ignore
        self._running = False

    def start(self) -> None:
        if self._running or not SUPPORTED:
            return
        self._running = True
        threading.Thread(target=self._loop, name="kiratally-hotkeys", daemon=True).start()

    def stop(self) -> None:
        self._running = False

    def _loop(self) -> None:
        held = False
        while self._running:
            binding = self.binding
            active = not self.paused and is_active(binding)
            if active and not held:
                held = True
                if binding is not None and not self._should_ignore(binding):
                    try:
                        self._on_press()
                    except Exception:
                        pass
            elif not active:
                held = False
            time.sleep(POLL_SECONDS)


class Capture:
    """Waits for the person to press and release a key combo or controller
    buttons, and turns what they held into a Binding."""

    def __init__(self) -> None:
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self, timeout: float = 15.0) -> Binding | None:
        """Blocks. None if cancelled, timed out or Esc was pressed."""
        if not SUPPORTED:
            return None
        self._cancel.clear()
        deadline = time.monotonic() + timeout
        # Wait for everything to be let go first (e.g. the click that started this).
        while (pressed_keys() or any(pad_states())) and time.monotonic() < deadline:
            if self._cancel.wait(POLL_SECONDS):
                return None
        keys: list[str] = []
        pad_mask = 0
        while time.monotonic() < deadline:
            if self._cancel.wait(POLL_SECONDS):
                return None
            now_keys = pressed_keys()
            now_pad = 0
            for bits in pad_states():
                now_pad |= bits
            if "esc" in now_keys and not keys:
                return None
            for k in now_keys:
                if k not in keys:
                    keys.append(k)
            pad_mask |= now_pad
            if (keys or pad_mask) and not now_keys and not now_pad:
                if pad_mask:
                    return binding_from_pad_mask(pad_mask)
                return keyboard_binding(keys)
        return None
