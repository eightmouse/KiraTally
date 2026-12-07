"""Auto-count: count +1 each time a chosen screen appears in the game window.

The person picks an area that shows the same thing on every encounter (or
reset), such as their own Pokemon's HP box in battle, and saves how it looks.
KiraTally then compares that area of the game window with the saved picture
several times a second. The wild Pokemon itself is never compared, since it
is different every time.

One appearance = one count. After counting, the next count needs the game to
have *left* that screen: the area gone AND the whole window looking different
from the snapshot (back on the map, a fade, a reset). Things that happen
inside a battle (a bouncing HP box while you pick a move, an attack
animation, "Got away safely!") can't count twice.

Pure logic only: the pixels come from capture.py.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
from operator import sub

SAMPLE_W = 32
SAMPLE_H = 32
SAMPLE_BYTES = SAMPLE_W * SAMPLE_H * 3

# Average per-channel difference (0-255) at which similarity reaches 0%.
# Identical game frames differ by ~0-3, so they score 95-100%; a different
# screen in the same area typically differs by 40+ and scores near 0%.
FULL_DIFFERENCE = 64.0

DEFAULT_THRESHOLD = 80  # percent
MIN_PRESENT = 0.15  # seconds the screen must stay before it counts (fast-forward makes battles short)
SCENE_LEFT = 0.5  # whole window below this vs. the snapshot = left the screen
MIN_LEFT = 0.35  # seconds it must have left before the next one can count
MAX_WAIT = 12.0  # area gone this long re-arms anyway (scene never changed)
LEGACY_MIN_GONE = 2.5  # triggers saved before the whole-window snapshot existed

# A picked area must have some detail. A plain one (all black from a fade, one
# flat colour) would match every fade-to-black and every blank screen.
MIN_CONTRAST = 10.0  # standard deviation of brightness, 0-255

# How far the area may have moved and still match (in sample cells, ~3% of
# the area each): Gen 4 HP boxes bounce while you pick a move.
SHIFT_X = 2
SHIFT_Y = 3


def similarity(a: bytes, b: bytes) -> float:
    """0.0 (different) to 1.0 (same) for two equally sized RGB samples."""
    if not a or len(a) != len(b):
        return 0.0
    diff = sum(map(abs, map(sub, a, b))) / len(a)
    return max(0.0, 1.0 - diff / FULL_DIFFERENCE)


def contrast(rgb: bytes) -> float:
    """How much detail a sample has: the spread of its brightness (0 = flat)."""
    if not rgb:
        return 0.0
    g = _gray(rgb)
    mean = sum(g) / len(g)
    return (sum((v - mean) ** 2 for v in g) / len(g)) ** 0.5


def _gray(rgb: bytes) -> bytes:
    return bytes((rgb[i] * 77 + rgb[i + 1] * 150 + rgb[i + 2] * 29) >> 8 for i in range(0, len(rgb), 3))


def _region_diff(a: bytes, b: bytes, w: int, h: int, ch: int, dx: int, dy: int) -> float:
    """Mean difference of a against b moved by (dx, dy), over the overlap."""
    x0, x1 = max(0, -dx), min(w, w - dx)
    total = count = 0
    for y in range(max(0, -dy), min(h, h - dy)):
        ra = a[(y * w + x0) * ch:(y * w + x1) * ch]
        rb = b[((y + dy) * w + x0 + dx) * ch:((y + dy) * w + x1 + dx) * ch]
        total += sum(map(abs, map(sub, ra, rb)))
        count += len(ra)
    return total / count if count else 255.0


CELL_TOLERANCE = 32  # a cell "matches" if its colour is within this (0-255, mean of R, G, B)


def _cells_matching(a: bytes, b: bytes, w: int, h: int, dx: int, dy: int) -> float:
    """Share of cells of a that match b moved by (dx, dy), over the overlap."""
    x0, x1 = max(0, -dx), min(w, w - dx)
    good = total = 0
    for y in range(max(0, -dy), min(h, h - dy)):
        ra = a[(y * w + x0) * 3:(y * w + x1) * 3]
        rb = b[((y + dy) * w + x0 + dx) * 3:((y + dy) * w + x1 + dx) * 3]
        d = list(map(abs, map(sub, ra, rb)))
        for i in range(0, len(d), 3):
            good += d[i] + d[i + 1] + d[i + 2] <= 3 * CELL_TOLERANCE
        total += len(d) // 3
    return good / total if total else 0.0


def shifted_similarity(ref: bytes, live: bytes, w: int = SAMPLE_W, h: int = SAMPLE_H,
                       max_dx: int = SHIFT_X, max_dy: int = SHIFT_Y) -> float:
    """How much of the picked area is on screen: the share of its cells that
    match, with the live area allowed to move a few cells (a bouncing HP box).
    Counting cells instead of averaging the difference means a few changed
    details (HP numbers, a gender symbol that differs between resets) only
    cost a few percent, while a different screen still scores low."""
    if not ref or len(ref) != len(live) or len(ref) != w * h * 3:
        return 0.0
    if similarity(ref, live) >= 0.97:
        return _cells_matching(ref, live, w, h, 0, 0)
    ga, gb = _gray(ref), _gray(live)
    best = min(
        ((dx, dy) for dx in range(-max_dx, max_dx + 1) for dy in range(-max_dy, max_dy + 1)),
        key=lambda o: _region_diff(ga, gb, w, h, 1, *o),
    )
    return _cells_matching(ref, live, w, h, *best)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text) -> bytes:
    try:
        data = base64.b64decode(str(text or ""), validate=True)
    except (TypeError, ValueError):
        return b""
    return data if len(data) == SAMPLE_BYTES else b""


@dataclass
class Trigger:
    """What to watch: which window, which area of it, and how it should look."""

    process: str = ""
    title: str = ""
    area: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)  # x, y, w, h as 0..1 of the window
    reference: bytes = b""  # the area, at the snapshot
    threshold: int = DEFAULT_THRESHOLD
    enabled: bool = False
    scene: bytes = b""  # the whole window, at the snapshot
    background: tuple[int, ...] = ()  # 15-bit colours on screen at the snapshot (shiny.py)

    @property
    def ready(self) -> bool:
        return (len(self.reference) == SAMPLE_BYTES and bool(self.process or self.title)
                and contrast(self.reference) >= MIN_CONTRAST)

    def to_dict(self) -> dict:
        return {
            "process": self.process,
            "title": self.title,
            "area": list(self.area),
            "reference": _b64(self.reference),
            "scene": _b64(self.scene),
            "bg": list(self.background),
            "threshold": self.threshold,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "Trigger":
        if not isinstance(data, dict):
            return cls()
        try:
            area = tuple(min(1.0, max(0.0, float(v))) for v in data.get("area") or (0, 0, 1, 1))
            if len(area) != 4 or area[2] <= 0 or area[3] <= 0:
                area = (0.0, 0.0, 1.0, 1.0)
            threshold = int(data.get("threshold", DEFAULT_THRESHOLD) or DEFAULT_THRESHOLD)
        except (TypeError, ValueError):
            return cls()
        reference = _unb64(data.get("reference"))
        scene = _unb64(data.get("scene"))
        if scene and contrast(scene) < MIN_CONTRAST:
            scene = b""
        trigger = cls(
            process=str(data.get("process") or ""),
            title=str(data.get("title") or ""),
            area=area,  # type: ignore[arg-type]
            reference=reference,
            threshold=min(99, max(50, threshold)),
            enabled=bool(data.get("enabled")),
            scene=scene,
            background=tuple(int(c) for c in data.get("bg") or [] if isinstance(c, int) and 0 <= c < 32768),
        )
        trigger.enabled = trigger.enabled and trigger.ready
        return trigger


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
    """Turns a stream of (time, area score, whole-window score) into counts.

    It starts disarmed, so opening the app (or turning auto-count on) in the
    middle of a battle doesn't count that battle. It arms once the game has
    left the screen, and counts the next time the area shows."""

    threshold: float = DEFAULT_THRESHOLD / 100
    min_present: float = MIN_PRESENT
    min_left: float = MIN_LEFT
    scene_left: float = SCENE_LEFT
    max_wait: float = MAX_WAIT
    legacy_min_gone: float = LEGACY_MIN_GONE
    armed: bool = False
    _present_since: float | None = field(default=None, repr=False)
    _gone_since: float | None = field(default=None, repr=False)
    _left_since: float | None = field(default=None, repr=False)

    def reset(self) -> None:
        self.armed = False
        self._present_since = self._gone_since = self._left_since = None

    @property
    def waiting_to_leave(self) -> bool:
        """Counted, area gone, but the game hasn't left the screen yet."""
        return not self.armed and self._gone_since is not None

    def update(self, now: float, score: float, scene: float | None = None) -> bool:
        """True when this frame completes a new appearance. `scene` is how
        much the whole window looks like the snapshot (None if unknown)."""
        if score >= self.threshold:
            self._gone_since = self._left_since = None
            if self._present_since is None:
                self._present_since = now
            if self.armed and now - self._present_since >= self.min_present:
                self.armed = False
                return True
            return False

        self._present_since = None
        if self._gone_since is None:
            self._gone_since = now
        if self.armed:
            return False
        if scene is None:
            if now - self._gone_since >= self.legacy_min_gone:
                self.armed = True
            return False
        if scene < self.scene_left:
            if self._left_since is None:
                self._left_since = now
        else:
            self._left_since = None
        if (self._left_since is not None and now - self._left_since >= self.min_left) or now - self._gone_since >= self.max_wait:
            self.armed = True
        return False
