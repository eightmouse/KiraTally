"""Auto-count: count +1 each time a chosen screen appears in the game window.

The person picks an area that shows the same thing on every encounter (or
reset), such as their own Pokemon's HP box in battle, and saves how it looks.
KiraTally then compares that area of the game window with the saved picture
several times a second. Each time it appears (after having been gone for a
moment) is one encounter. The wild Pokemon itself is never compared, since it
is different every time.

Pure logic only: the pixels come from capture.py.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field

SAMPLE_W = 32
SAMPLE_H = 32
SAMPLE_BYTES = SAMPLE_W * SAMPLE_H * 3

# Average per-channel difference (0-255) at which similarity reaches 0%.
# Identical game frames differ by ~0-3, so they score 95-100%; a different
# screen in the same area typically differs by 40+ and scores near 0%.
FULL_DIFFERENCE = 64.0

DEFAULT_THRESHOLD = 80  # percent
MIN_PRESENT = 0.25  # seconds the screen must stay before it counts
MIN_GONE = 1.5  # seconds it must be gone before the next one can count


def similarity(a: bytes, b: bytes) -> float:
    """0.0 (different) to 1.0 (same) for two equally sized RGB samples."""
    if not a or len(a) != len(b):
        return 0.0
    diff = sum(abs(x - y) for x, y in zip(a, b)) / len(a)
    return max(0.0, 1.0 - diff / FULL_DIFFERENCE)


@dataclass
class Trigger:
    """What to watch: which window, which area of it, and how it should look."""

    process: str = ""
    title: str = ""
    area: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)  # x, y, w, h as 0..1 of the window
    reference: bytes = b""
    threshold: int = DEFAULT_THRESHOLD
    enabled: bool = False

    @property
    def ready(self) -> bool:
        return len(self.reference) == SAMPLE_BYTES and bool(self.process or self.title)

    def to_dict(self) -> dict:
        return {
            "process": self.process,
            "title": self.title,
            "area": list(self.area),
            "reference": base64.b64encode(self.reference).decode("ascii"),
            "threshold": self.threshold,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "Trigger":
        if not isinstance(data, dict):
            return cls()
        try:
            area = tuple(min(1.0, max(0.0, float(v))) for v in data.get("area", (0, 0, 1, 1)))
            if len(area) != 4 or area[2] <= 0 or area[3] <= 0:
                area = (0.0, 0.0, 1.0, 1.0)
            reference = base64.b64decode(str(data.get("reference") or ""), validate=True)
        except (TypeError, ValueError):
            return cls()
        if len(reference) != SAMPLE_BYTES:
            reference = b""
        threshold = int(data.get("threshold", DEFAULT_THRESHOLD) or DEFAULT_THRESHOLD)
        return cls(
            process=str(data.get("process") or ""),
            title=str(data.get("title") or ""),
            area=area,  # type: ignore[arg-type]
            reference=reference,
            threshold=min(99, max(50, threshold)),
            enabled=bool(data.get("enabled")) and len(reference) == SAMPLE_BYTES,
        )


def pick_window(windows: list, trigger: Trigger):
    """The open window that best matches the saved one. Emulators often put
    the game name or FPS in the title, so the program counts for more than
    the exact title."""
    same_title = [w for w in windows if w.title == trigger.title]
    for w in same_title:
        if w.process == trigger.process:
            return w
    same_process = [w for w in windows if trigger.process and w.process == trigger.process]
    if same_process:
        return same_process[0]
    return same_title[0] if same_title else None


@dataclass
class Detector:
    """Turns a stream of (time, similarity) into counts: one per appearance.

    It starts disarmed, so opening the app (or turning auto-count on) in the
    middle of a battle doesn't count that battle."""

    threshold: float = DEFAULT_THRESHOLD / 100
    min_present: float = MIN_PRESENT
    min_gone: float = MIN_GONE
    armed: bool = False
    _present_since: float | None = field(default=None, repr=False)
    _gone_since: float | None = field(default=None, repr=False)

    def reset(self) -> None:
        self.armed = False
        self._present_since = None
        self._gone_since = None

    def update(self, now: float, score: float) -> bool:
        """True when this frame completes a new appearance."""
        if score >= self.threshold:
            self._gone_since = None
            if self._present_since is None:
                self._present_since = now
            if self.armed and now - self._present_since >= self.min_present:
                self.armed = False
                return True
        else:
            self._present_since = None
            if self._gone_since is None:
                self._gone_since = now
            if not self.armed and now - self._gone_since >= self.min_gone:
                self.armed = True
        return False
