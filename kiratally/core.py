"""Everything KiraTally knows that doesn't need a window or Windows itself:
the Pokedex, hotkey strings, the counter and the save file.

Nothing here imports pywebview or ctypes, so it runs (and is tested) anywhere.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

SCHEMA = 2

# ---------------------------------------------------------------- paths


def resource_root() -> Path:
    """Folder holding assets/ (inside the one-file exe, or the repo)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def resource_path(*parts: str) -> Path:
    return resource_root().joinpath("assets", *parts)


def app_dir() -> Path:
    """Folder of the exe, or the repo root. 1.x kept kira_data.json here."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    override = os.environ.get("KIRATALLY_DATA_DIR")
    if override:
        return Path(override)
    return Path(os.environ.get("APPDATA") or Path.home()) / "KiraTally"


# ---------------------------------------------------------------- Pokedex

# Shiny sprite sets in assets/: each covers #1 up to its last Pokemon.
# Shiny sprite sets in assets/, each covering #1 up to its last Pokemon.
SPRITE_SETS = {"gen3": 386, "frlg": 386, "gen4": 493, "gen5": 649}  # Emerald, FireRed/LeafGreen, Platinum, Black/White

# The game you're playing decides the sprites you see, which Pokemon the
# picker offers and which colours the shiny check looks for. "all" shows
# Black/White sprites (the latest set with everyone) and checks every set,
# so it recognises whichever game is actually on screen.
GAMES = {
    "all": {"show": "gen5", "check": None, "max": 649},
    "rse": {"show": "gen3", "check": ("gen3",), "max": 386},
    "frlg": {"show": "frlg", "check": ("frlg",), "max": 386},
    "gen4": {"show": "gen4", "check": ("gen4",), "max": 493},
    "gen5": {"show": "gen5", "check": ("gen5",), "max": 649},
}
OLD_STYLES = {"auto": "all", "gen3": "rse", "gen4": "gen4", "gen5": "gen5"}  # the 3.0 sprite-style setting

# Emulators like mGBA put the ROM's internal name in the window title
# ("POKEMON LEAF", "POKEMON EMER"): enough to know the game.
_TITLE_GAMES = [
    (("POKEMON FIRE", "POKEMON LEAF", "FIRERED", "LEAFGREEN"), "frlg"),
    (("POKEMON EMER", "POKEMON RUBY", "POKEMON SAPP", "EMERALD", "SAPPHIRE"), "rse"),
    (("POKEMON PL", "POKEMON D", "POKEMON P", "POKEMON HG", "POKEMON SS", "PLATINUM", "HEARTGOLD", "SOULSILVER"), "gen4"),
    (("POKEMON B", "POKEMON W", "POKEMON BLACK", "POKEMON WHITE"), "gen5"),
]


def game_from_title(title: str) -> str | None:
    """The game a window title names, or None if it doesn't say."""
    t = " ".join((title or "").upper().replace("É", "E").split())
    for needles, game in _TITLE_GAMES:
        for needle in needles:
            if needle in t:
                return game
    return None
GENERATION_ENDS = (151, 251, 386, 493, 649)


def generation(dex: int) -> int:
    for gen, last in enumerate(GENERATION_ENDS, start=1):
        if dex <= last:
            return gen
    return len(GENERATION_ENDS) + 1


def native_style(dex: int) -> str:
    """The sprite set of the Pokemon's own era (Gen 1-3 use the Gen 3 look)."""
    return f"gen{max(3, generation(dex))}"


@dataclass(frozen=True)
class Pokemon:
    dex: int
    name: str

    @property
    def generation(self) -> int:
        return generation(self.dex)


class Pokedex:
    def __init__(self, entries: list[Pokemon]) -> None:
        self.entries = sorted(entries, key=lambda p: p.dex)
        self.by_dex = {p.dex: p for p in self.entries}

    @classmethod
    def load(cls, path: Path | None = None) -> "Pokedex":
        try:
            data = json.loads((path or resource_path("pokedex.json")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = []
        entries = []
        for item in data if isinstance(data, list) else []:
            try:
                dex, name = int(item["dex"]), str(item["name"]).strip()
            except (KeyError, TypeError, ValueError):
                continue
            if dex >= 1 and name:
                entries.append(Pokemon(dex, name))
        return cls(entries)

    @property
    def max_dex(self) -> int:
        return max(self.by_dex, default=0)

    def get(self, dex: int) -> Pokemon | None:
        return self.by_dex.get(int(dex))

    def sprite_path(self, dex: int, style: str = "auto", root: Path | None = None) -> Path | None:
        """The shiny sprite in the chosen style, or the Pokemon's own era's
        style when the chosen set doesn't have it (e.g. Gen 3 style for #400)."""
        dex = int(dex)
        root = root or resource_path()
        order = [style] if style in SPRITE_SETS else []
        order += [native_style(dex), "gen5", "gen4", "gen3", "frlg"]
        for key in order:
            if dex <= SPRITE_SETS.get(key, 0):
                path = root / key / f"{dex}_shiny.png"
                if path.is_file():
                    return path
        return None


# ---------------------------------------------------------------- hotkeys

# Keyboard tokens -> Windows virtual-key codes. Each token is one physical key
# (Win matches either Windows key).
KEYBOARD_VKS: dict[str, tuple[int, ...]] = {
    "ctrl": (0x11,), "shift": (0x10,), "alt": (0x12,), "win": (0x5B, 0x5C),
    "space": (0x20,), "enter": (0x0D,), "tab": (0x09,), "esc": (0x1B,), "backspace": (0x08,),
    "up": (0x26,), "down": (0x28,), "left": (0x25,), "right": (0x27,),
    "insert": (0x2D,), "delete": (0x2E,), "home": (0x24,), "end": (0x23,),
    "pageup": (0x21,), "pagedown": (0x22,),
    "numplus": (0x6B,), "numminus": (0x6D,), "nummul": (0x6A,), "numdiv": (0x6F,), "numdot": (0x6E,),
    "semicolon": (0xBA,), "equals": (0xBB,), "comma": (0xBC,), "minus": (0xBD,), "period": (0xBE,),
    "slash": (0xBF,), "backtick": (0xC0,), "lbracket": (0xDB,), "backslash": (0xDC,),
    "rbracket": (0xDD,), "quote": (0xDE,),
}
for _c in "abcdefghijklmnopqrstuvwxyz":
    KEYBOARD_VKS[_c] = (ord(_c.upper()),)
for _d in "0123456789":
    KEYBOARD_VKS[_d] = (ord(_d),)
    KEYBOARD_VKS["num" + _d] = (0x60 + int(_d),)
for _n in range(1, 25):
    KEYBOARD_VKS[f"f{_n}"] = (0x6F + _n,)

KEYBOARD_ALIASES = {"control": "ctrl", "windows": "win", "escape": "esc", "return": "enter"}
MODIFIERS = ("ctrl", "shift", "alt", "win")

KEY_LABELS = {
    "ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "win": "Win", "space": "Space", "enter": "Enter",
    "tab": "Tab", "esc": "Esc", "backspace": "Backspace", "up": "↑", "down": "↓",
    "left": "←", "right": "→", "insert": "Ins", "delete": "Del", "home": "Home", "end": "End",
    "pageup": "PgUp", "pagedown": "PgDn", "numplus": "Num +", "numminus": "Num −",
    "nummul": "Num *", "numdiv": "Num /", "numdot": "Num .", "semicolon": ";", "equals": "=",
    "comma": ",", "minus": "-", "period": ".", "slash": "/", "backtick": "`", "lbracket": "[",
    "backslash": "\\", "rbracket": "]", "quote": "'",
}

# Controller tokens -> bits in a 32-bit state: XInput's 16 button bits, plus
# two of our own for the analog triggers (pressed past half way).
PAD_BITS: dict[str, int] = {
    "dpad_up": 0x0001, "dpad_down": 0x0002, "dpad_left": 0x0004, "dpad_right": 0x0008,
    "start": 0x0010, "back": 0x0020, "l3": 0x0040, "r3": 0x0080,
    "lb": 0x0100, "rb": 0x0200, "a": 0x1000, "b": 0x2000, "x": 0x4000, "y": 0x8000,
    "lt": 0x10000, "rt": 0x20000,
}
PAD_ALIASES = {
    "cross": "a", "south": "a", "circle": "b", "east": "b", "square": "x", "west": "x",
    "triangle": "y", "north": "y", "l1": "lb", "r1": "rb", "l2": "lt", "r2": "rt",
    "select": "back", "share": "back", "minus": "back", "options": "start", "plus": "start",
}
PAD_BUTTON_INDEX = ["a", "b", "x", "y", "lb", "rb", "back", "start", "l3", "r3"]  # 1.x "buttonN"
PAD_ORDER = list(PAD_BITS)
PAD_LABELS = {
    "dpad_up": "D-pad ↑", "dpad_down": "D-pad ↓", "dpad_left": "D-pad ←",
    "dpad_right": "D-pad →", "start": "Start", "back": "Back", "l3": "L3", "r3": "R3",
    "lb": "LB", "rb": "RB", "lt": "LT", "rt": "RT", "a": "A", "b": "B", "x": "X", "y": "Y",
}


@dataclass(frozen=True)
class Binding:
    kind: str  # "keyboard" or "controller"
    tokens: tuple[str, ...]
    vk_groups: tuple[tuple[int, ...], ...] = ()
    pad_mask: int = 0

    @property
    def text(self) -> str:
        joined = "+".join(self.tokens)
        return "pad:" + joined if self.kind == "controller" else joined

    @property
    def labels(self) -> list[str]:
        if self.kind == "controller":
            return [PAD_LABELS[t] for t in self.tokens]
        return [KEY_LABELS.get(t, t.upper()) for t in self.tokens]

    def to_ui(self) -> dict:
        return {"text": self.text, "kind": self.kind, "keys": self.labels}


def _split(text: str) -> list[str]:
    return [p.strip().lower() for p in text.split("+") if p.strip()]


def keyboard_binding(tokens: list[str]) -> Binding:
    canon: list[str] = []
    for raw in tokens:
        token = KEYBOARD_ALIASES.get(raw, raw)
        if token not in KEYBOARD_VKS:
            raise ValueError(f"Unsupported key: {raw}")
        if token not in canon:
            canon.append(token)
    if not canon:
        raise ValueError("Pick at least one key.")
    canon.sort(key=lambda t: MODIFIERS.index(t) if t in MODIFIERS else len(MODIFIERS))
    return Binding("keyboard", tuple(canon), vk_groups=tuple(KEYBOARD_VKS[t] for t in canon))


def controller_binding(tokens: list[str]) -> Binding:
    canon: set[str] = set()
    for raw in tokens:
        token = PAD_ALIASES.get(raw, raw)
        if token.startswith("button") and token[6:].isdigit():
            idx = int(token[6:])
            if idx >= len(PAD_BUTTON_INDEX):
                raise ValueError(f"Unsupported controller button: {raw}")
            token = PAD_BUTTON_INDEX[idx]
        if token not in PAD_BITS:
            raise ValueError(f"Unsupported controller button: {raw}")
        canon.add(token)
    if not canon:
        raise ValueError("Pick at least one button.")
    ordered = tuple(t for t in PAD_ORDER if t in canon)
    mask = 0
    for t in ordered:
        mask |= PAD_BITS[t]
    return Binding("controller", ordered, pad_mask=mask)


def parse_binding(text: str) -> Binding | None:
    """Parse a saved hotkey ("ctrl+r", "pad:lb+rb"). Empty means no hotkey."""
    text = (text or "").strip().lower()
    if not text:
        return None
    if text.startswith("pad:"):
        return controller_binding(_split(text[4:]))
    return keyboard_binding(_split(text))


def binding_from_pad_mask(mask: int) -> Binding:
    return controller_binding([t for t in PAD_ORDER if mask & PAD_BITS[t]])


# ---------------------------------------------------------------- save file


def _today() -> str:
    return date.today().isoformat()


DEFAULT_ODDS = 8192
IDLE_GAP = 300.0  # seconds between counts above this aren't hunting time


def _num(value, default, low, high, kind=int):
    try:
        return min(high, max(low, kind(value)))
    except (TypeError, ValueError):
        return default


def chance_by_now(count: int, odds: int) -> float:
    """Chance (0..1) that at least one of `count` encounters was shiny."""
    if odds <= 1:
        return 1.0 if count > 0 else 0.0
    return 1.0 - (1.0 - 1.0 / odds) ** max(0, count)


@dataclass
class Hunt:
    dex: int = 1
    count: int = 0
    started: str = field(default_factory=_today)
    odds: int = DEFAULT_ODDS  # 1 in this many
    seconds: float = 0.0  # time spent hunting (gaps over IDLE_GAP left out)
    sightings: int = 0  # encounters where the hunted Pokemon itself showed up

    def add_time(self, gap: float) -> None:
        if 0 < gap <= IDLE_GAP:
            self.seconds += gap

    @classmethod
    def from_dict(cls, data: dict) -> "Hunt":
        return cls(
            dex=_num(data.get("dex", 1), 1, 1, 10_000),
            count=_num(data.get("count", 0), 0, 0, 10**9),
            started=str(data.get("started") or _today()),
            odds=_num(data.get("odds", DEFAULT_ODDS), DEFAULT_ODDS, 1, 1_000_000),
            seconds=_num(data.get("seconds", 0), 0.0, 0.0, 10.0**9, float),
            sightings=_num(data.get("sightings", 0), 0, 0, 10**9),
        )


@dataclass
class Find:
    """A shiny found: what, after how many, when."""
    dex: int
    count: int
    seconds: float
    date: str = field(default_factory=_today)
    bonus: bool = False  # a shiny that wasn't the hunted Pokemon
    during: int = 0  # for a bonus: the Pokemon being hunted at the time

    @classmethod
    def from_dict(cls, data: dict) -> "Find":
        return cls(
            dex=_num(data.get("dex", 1), 1, 1, 10_000),
            count=_num(data.get("count", 0), 0, 0, 10**9),
            seconds=_num(data.get("seconds", 0), 0.0, 0.0, 10.0**9, float),
            date=str(data.get("date") or _today()),
            bonus=bool(data.get("bonus", False)),
            during=_num(data.get("during", 0), 0, 0, 10_000),
        )


@dataclass
class State:
    hunts: list[Hunt] = field(default_factory=lambda: [Hunt()])
    active: int = 0
    hotkey: str = ""
    theme: str | None = None
    on_top: bool = False
    auto: dict = field(default_factory=dict)  # autocount.Trigger.to_dict()
    finds: list[Find] = field(default_factory=list)
    focus: bool = False  # compact window
    width: int = 960  # window width (design px) in each mode
    focus_width: int = 480
    game: str = "all"  # a GAMES key

    @property
    def hunt(self) -> Hunt:
        if not self.hunts:
            self.hunts.append(Hunt())
        self.active = min(max(self.active, 0), len(self.hunts) - 1)
        return self.hunts[self.active]

    def to_dict(self) -> dict:
        return {
            "schema": SCHEMA,
            "hotkey": self.hotkey,
            "theme": self.theme,
            "on_top": self.on_top,
            "auto": self.auto,
            "finds": [f.__dict__.copy() for f in self.finds],
            "focus": self.focus,
            "width": self.width,
            "focus_width": self.focus_width,
            "game": self.game,
            "active": self.active,
            "hunts": [h.__dict__.copy() for h in self.hunts],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "State":
        if "hunts" not in data:  # 1.x kira_data.json
            data = {"hotkey": data.get("hotkey", ""), "hunts": [{"dex": data.get("dex", 1), "count": data.get("count", 0)}]}
        hunts = [Hunt.from_dict(h) for h in data.get("hunts") or [] if isinstance(h, dict)] or [Hunt()]
        theme = data.get("theme")
        state = cls(
            hunts=hunts,
            active=int(data.get("active", 0) or 0),
            hotkey="",
            theme=theme if theme in ("light", "dark") else None,
            on_top=bool(data.get("on_top", False)),
            auto=data.get("auto") if isinstance(data.get("auto"), dict) else {},
            finds=[Find.from_dict(f) for f in data.get("finds") or [] if isinstance(f, dict)],
            focus=bool(data.get("focus", False)),
            width=_num(data.get("width", 960), 960, 640, 3840),
            focus_width=_num(data.get("focus_width", 480), 480, 320, 1920),
            game=data.get("game") if data.get("game") in GAMES else OLD_STYLES.get(data.get("sprite_style"), "all"),
        )
        try:
            binding = parse_binding(str(data.get("hotkey") or ""))
            state.hotkey = binding.text if binding else ""
        except ValueError:
            state.hotkey = ""
        return state


class Store:
    """Reads and writes data.json. Writes go through a temp file so a crash
    mid-write never loses the count."""

    def __init__(self, folder: Path | None = None, legacy: Path | None = None) -> None:
        self.path = (folder or data_dir()) / "data.json"
        self.legacy = legacy if legacy is not None else app_dir() / "kira_data.json"

    def load(self) -> State:
        for path in (self.path, self.legacy):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict):
                return State.from_dict(data)
        return State()

    def save(self, state: State) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(state.to_dict(), indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass
