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

# Spotting a shiny of *any* Pokemon (a bonus shiny) checks hundreds of
# candidates at once, so it asks for much more before it believes it.
BONUS_MIN_COLOURS = 4  # shiny-only colours a Pokemon needs to be a candidate at all
BONUS_SHINY = 0.75  # share of them on screen
BONUS_NORMAL = 0.15  # most its normal-only colours may show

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
    shiny_px: tuple[int, ...] = ()  # sprite pixels of each shiny colour, front sprite
    shiny_px_back: tuple[int, ...] = ()  # ...and back sprite


@dataclass(frozen=True)
class Bonus:
    dex: int
    hits: int  # shiny-only colours seen
    score: float  # share of them seen
    style: str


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

    def looks(self, dex: int, sets=None) -> list[Look]:
        """Every sprite set (or only `sets`) with enough unique colours on both
        sides to tell normal and shiny apart."""
        out = []
        for style, table in self._data.items():
            if sets is not None and style not in sets:
                continue
            entry = table.get(str(int(dex))) if isinstance(table, dict) else None
            if not entry:
                continue
            n = tuple(_key(c) for c, _ in entry.get("n", []))
            s = tuple(_key(c) for c, _ in entry.get("s", []))
            front = tuple(int(p) for p in entry.get("f", [])) or tuple(int(p) for _, p in entry.get("s", []))
            back = tuple(int(p) for p in entry.get("b", []))
            if len(n) >= 2 and len(s) >= 2:
                out.append(Look(style, n, s, front, back))
        return out

    def can_check(self, dex: int, sets=None) -> bool:
        return bool(self.looks(dex, sets))

    def all_looks(self, sets=None) -> list[tuple[int, Look]]:
        """(dex, look) for every Pokemon in every set (or only `sets`), built once per choice."""
        cache = self.__dict__.setdefault("_all", {})
        key = tuple(sets) if sets is not None else None
        if key not in cache:
            dexes = sorted({int(d) for table in self._data.values() if isinstance(table, dict) for d in table})
            cache[key] = [(d, look) for d in dexes for look in self.looks(d, sets)]
        return cache[key]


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


def _profile_gap(look: Look, counts: Counter, background: frozenset) -> float:
    """How differently the look's shiny colours are spread on screen than in
    its sprite (0 = same proportions). Tells apart Pokemon that share every
    shiny colour (Ledyba and Ledian) by how much of each there is."""
    best = 2.0
    for px in (look.shiny_px, look.shiny_px_back):  # it shows its front (wild) or back (yours)
        pairs = [(counts.get(c, 0), p) for c, p in zip(look.shiny, px) if c not in background]
        seen, want = sum(a for a, _ in pairs), sum(b for _, b in pairs)
        if seen and want:
            best = min(best, sum(abs(a / seen - b / want) for a, b in pairs))
    return best


def spot_any_shiny(on_screen: frozenset, candidates: list[tuple[int, Look]],
                   background: frozenset = frozenset(), skip: frozenset = frozenset(),
                   counts: Counter | None = None) -> Bonus | None:
    """A shiny of any Pokemon on screen, or None. When related Pokemon share
    colours (an evolution line), the one matching the most of its own shiny
    colours wins, then the one whose colours are spread most like on screen
    (needs `counts`). Colours already on screen at setup never count, so your
    own shiny partner standing in every battle isn't news."""
    found: list[tuple[Bonus, Look]] = []
    for dex, look in candidates:
        if dex in skip:
            continue
        shiny = [c for c in look.shiny if c not in background]
        if len(shiny) < BONUS_MIN_COLOURS:
            continue
        hits = sum(c in on_screen for c in shiny)
        score = hits / len(shiny)
        if score < BONUS_SHINY:
            continue
        if sum(c in on_screen for c in look.normal) / len(look.normal) > BONUS_NORMAL:
            continue
        found.append((Bonus(dex, hits, score, look.style), look))
    if not found:
        return None
    # Among the near-best matches (relatives often differ by one colour), the
    # one whose colour proportions fit the screen best is the one shown.
    top = max(b.hits for b, _ in found)
    near = [(b, look) for b, look in found if b.hits >= top - 1]
    if counts is None or len(near) == 1:
        return max(near, key=lambda bl: (bl[0].hits, bl[0].score))[0]
    return min(near, key=lambda bl: (_profile_gap(bl[1], counts, background), -bl[0].hits))[0]


LEARN_FROM = 4  # encounters needed before the learned background replaces the setup snapshot
LEARN_SHARE = 0.75  # a colour in at least this share of recent encounters is background


def learned_background(history: list, setup: frozenset = frozenset(),
                       min_encounters: int = LEARN_FROM, share: float = LEARN_SHARE) -> frozenset:
    """Colours that are part of the scenery: on screen in almost every recent
    encounter (battle background, UI, your own Pokemon, even a shiny one).
    A shiny that happened to be on screen when auto-count was set up shows up
    in one encounter only, so it never gets locked out. Until enough
    encounters are seen, the colours of the setup snapshot stand in."""
    if len(history) < min_encounters:
        return setup
    need = share * len(history)
    seen: Counter = Counter()
    for colours_of_encounter in history:
        seen.update(colours_of_encounter)
    return frozenset(c for c, n in seen.items() if n >= need)
