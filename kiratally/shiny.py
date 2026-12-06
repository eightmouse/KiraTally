"""Spotting the Pokemon you hunt on screen, and whether it's shiny.

assets/palettes.json lists, for every Pokemon and sprite set (Emerald,
Platinum, Black/White), the colours only its normal form has and the colours
only its shiny form has (from front and back sprites). The DS and GBA store
colours with 5 bits per channel, so a frame of the game window is reduced to
the same 15-bit colours and counted. If most of the shiny-only colours are
on screen and the normal-only ones aren't, the hunted Pokemon is there and
shiny. The side of the battle doesn't matter: a starter you just picked
(your side, back sprite) and a wild one (far side, front sprite) are found
the same way.

Colours already on screen at setup (the battle background) are ignored, so
a background that happens to share a shiny colour can't trigger it.

Pure logic: frames come from capture.py.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

MIN_PIXELS = 6  # a colour must cover this many screen pixels to count as present
PRESENT = 0.5  # share of a form's own colours that must be on screen
MARGIN = 0.3  # ...and by how much more than the other form's

_TO5 = bytes(v >> 3 for v in range(256))

Colour = tuple[int, int, int]


def _key(c: int) -> Colour:
    return (c >> 10, (c >> 5) & 31, c & 31)


def colours(rgb: bytes) -> Counter:
    """Count the 15-bit colours of an RGB frame."""
    q = rgb.translate(_TO5)
    return Counter(zip(q[0::3], q[1::3], q[2::3]))


def present(counts: Counter, min_pixels: int = MIN_PIXELS) -> frozenset:
    return frozenset(c for c, n in counts.items() if n >= min_pixels)


@dataclass(frozen=True)
class Look:
    """One sprite set's unique colours for one Pokemon."""
    style: str
    normal: tuple[Colour, ...]
    shiny: tuple[Colour, ...]


@dataclass(frozen=True)
class Verdict:
    state: str  # "shiny", "normal" or "absent"
    score: float  # share of the winning form's colours seen
    style: str = ""


class Palettes:
    def __init__(self, data: dict) -> None:
        self._data = data if isinstance(data, dict) else {}

    @classmethod
    def load(cls, path: Path | None = None) -> "Palettes":
        from .core import resource_path

        try:
            return cls(json.loads((path or resource_path("palettes.json")).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls({})

    def looks(self, dex: int) -> list[Look]:
        """Every sprite set with enough unique colours on both sides to tell
        normal and shiny apart."""
        out = []
        for style, table in self._data.items():
            entry = table.get(str(int(dex))) if isinstance(table, dict) else None
            if not entry:
                continue
            n = tuple(_key(c) for c, _ in entry.get("n", []))
            s = tuple(_key(c) for c, _ in entry.get("s", []))
            if len(n) >= 2 and len(s) >= 2:
                out.append(Look(style, n, s))
        return out

    def can_check(self, dex: int) -> bool:
        return bool(self.looks(dex))


def judge(on_screen: frozenset, looks: list[Look], background: frozenset = frozenset()) -> Verdict:
    """Is the hunted Pokemon on screen, and is it shiny? Shiny colours in
    `background` (seen at setup, where the Pokemon wasn't shiny) don't count,
    so a background that shares one can't pass for a shiny. Normal colours
    aren't filtered: the setup snapshot may show the normal Pokemon itself."""
    best = Verdict("absent", 0.0)
    for look in looks:
        normal = list(look.normal)
        shiny = [c for c in look.shiny if c not in background]
        if len(normal) < 2:
            continue
        fn = sum(c in on_screen for c in normal) / len(normal)
        can_tell = len(shiny) >= 2  # too few shiny colours left: can't call a shiny
        fs = sum(c in on_screen for c in shiny) / len(shiny) if can_tell else 0.0
        if can_tell and fs >= PRESENT and fs - fn >= MARGIN and fs > best.score:
            best = Verdict("shiny", fs, look.style)
        elif fn >= PRESENT and fn - fs >= MARGIN and fn > best.score and best.state != "shiny":
            best = Verdict("normal", fn, look.style)
    return best
