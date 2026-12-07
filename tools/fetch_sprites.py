#!/usr/bin/env python3
"""Fetch Pokedex names and shiny sprites from PokeAPI's public repositories.

Run once by a developer when adding Pokemon; the app itself never downloads.

    python tools/fetch_sprites.py STAGING_DIR [--install] [--palettes]

Everything is downloaded into STAGING_DIR first and checked (real PNGs of the
expected size, every name present). With --install the checked files are
copied into assets/:

    assets/pokedex.json                 [{"dex": 1, "name": "Bulbasaur"}, ...]  #1-649
    assets/gen4/<dex>_shiny.png         Platinum shiny front sprites, #1-493 (80x80)
    assets/gen5/<dex>_shiny.png         Black/White shiny front sprites, #1-649 (96x96)
    assets/frlg/<dex>_shiny.png         FireRed/LeafGreen shiny front sprites, #1-386 (64x64)

With --palettes it also downloads the normal front, normal back and shiny
back sprites of each set (Gen 3 backs from Ruby/Sapphire) and writes
assets/palettes.json: for every Pokemon and set, the colours only its
normal form has and the colours only its shiny form has. KiraTally uses
those to spot the shiny on screen; the extra images aren't shipped.
Needs Pillow (developer tool only).

Sources (raw.githubusercontent.com):
    PokeAPI/pokeapi  data/v2/csv/pokemon_species_names.csv
    PokeAPI/sprites  sprites/pokemon/versions/generation-iv/platinum/shiny/<dex>.png
    PokeAPI/sprites  sprites/pokemon/versions/generation-v/black-white/shiny/<dex>.png

Pokemon and its sprites are (c) Nintendo / Creatures Inc. / GAME FREAK inc.
"""
from __future__ import annotations

import csv
import io
import json
import shutil
import struct
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MAX_DEX = 649
NAMES_URL = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/pokemon_species_names.csv"
SETS = {
    "gen4": ("https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/platinum/shiny/{}.png", 493, (80, 80)),
    "gen5": ("https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-v/black-white/shiny/{}.png", 649, (96, 96)),
    "frlg": ("https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/firered-leafgreen/shiny/{}.png", 386, (64, 64)),
}
PAL_BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/"
PAL_SETS = {  # style: (last dex, size, {kind: url pattern})
    "gen3": (386, (64, 64), {
        "front": PAL_BASE + "generation-iii/emerald/{}.png",
        "back": PAL_BASE + "generation-iii/ruby-sapphire/back/{}.png",
        "back_shiny": PAL_BASE + "generation-iii/ruby-sapphire/back/shiny/{}.png"}),
    "gen4": (493, (80, 80), {
        "front": PAL_BASE + "generation-iv/platinum/{}.png",
        "back": PAL_BASE + "generation-iv/platinum/back/{}.png",
        "back_shiny": PAL_BASE + "generation-iv/platinum/back/shiny/{}.png"}),
    "gen5": (649, (96, 96), {
        "front": PAL_BASE + "generation-v/black-white/{}.png",
        "back": PAL_BASE + "generation-v/black-white/back/{}.png",
        "back_shiny": PAL_BASE + "generation-v/black-white/back/shiny/{}.png"}),
    "frlg": (386, (64, 64), {
        "front": PAL_BASE + "generation-iii/firered-leafgreen/{}.png",
        "back": PAL_BASE + "generation-iii/firered-leafgreen/back/{}.png",
        "back_shiny": PAL_BASE + "generation-iii/firered-leafgreen/back/shiny/{}.png"}),
}
PAL_KEEP = 12  # most common unique colours kept per form
ENGLISH = "9"
HEADERS = {"User-Agent": "KiraTally-asset-fetch/1.0"}
REPO = Path(__file__).resolve().parent.parent


def get(url: str, tries: int = 4) -> bytes:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
                return r.read()
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(1 + attempt)
    raise RuntimeError("unreachable")


def png_size(data: bytes) -> tuple[int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    return struct.unpack(">II", data[16:24])


def fetch_names(stage: Path) -> list[dict]:
    raw = get(NAMES_URL)
    (stage / "pokemon_species_names.csv").write_bytes(raw)
    names = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        if row["local_language_id"] == ENGLISH:
            dex = int(row["pokemon_species_id"])
            if 1 <= dex <= MAX_DEX:
                names[dex] = row["name"].strip()
    missing = [d for d in range(1, MAX_DEX + 1) if not names.get(d)]
    if missing:
        raise SystemExit(f"names missing for {missing[:10]}...")
    entries = [{"dex": d, "name": names[d]} for d in range(1, MAX_DEX + 1)]
    (stage / "pokedex.json").write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
    return entries


def fetch_set(stage: Path, key: str) -> None:
    url, count, size = SETS[key]
    folder = stage / key
    folder.mkdir(parents=True, exist_ok=True)

    def one(dex: int) -> str | None:
        target = folder / f"{dex}_shiny.png"
        if target.exists() and png_size(target.read_bytes()) == size:
            return None
        data = get(url.format(dex))
        got = png_size(data)
        if got != size:
            return f"{key} #{dex}: {got[0]}x{got[1]}, expected {size[0]}x{size[1]}"
        target.write_bytes(data)
        return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        problems = [p for p in pool.map(one, range(1, count + 1)) if p]
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"{key}: {count} sprites OK")


def fetch_palette_sprites(stage: Path) -> None:
    jobs = []
    for style, (last, size, kinds) in PAL_SETS.items():
        for kind, url in kinds.items():
            folder = stage / "pal" / style / kind
            folder.mkdir(parents=True, exist_ok=True)
            jobs += [(folder / f"{d}.png", url.format(d), size) for d in range(1, last + 1)]

    def one(job) -> str | None:
        target, url, size = job
        if target.exists() and png_size(target.read_bytes()) == size:
            return None
        data = get(url)
        if png_size(data) != size:
            return f"{url}: wrong size"
        target.write_bytes(data)
        return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        problems = [p for p in pool.map(one, jobs) if p]
    if problems:
        raise SystemExit(chr(10).join(problems[:20]))
    print(f"palette sprites: {len(jobs)} OK")


def _colours(paths: list[Path]) -> dict[int, int]:
    """15-bit colour (as the DS/GBA store it) -> opaque pixel count."""
    from PIL import Image  # developer-only dependency

    counts: dict[int, int] = {}
    for path in paths:
        img = Image.open(path).convert("RGBA")
        for r, g, b, a in img.getdata():
            if a >= 128:
                key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
                counts[key] = counts.get(key, 0) + 1
    return counts


def _near(key: int, others) -> bool:
    r, g, b = key >> 10, (key >> 5) & 31, key & 31
    for o in others:
        if abs(r - (o >> 10)) <= 1 and abs(g - ((o >> 5) & 31)) <= 1 and abs(b - (o & 31)) <= 1:
            return True
    return False


def build_palettes(stage: Path) -> dict:
    out: dict = {}
    for style, (last, _size, _kinds) in PAL_SETS.items():
        out[style] = {}
        for dex in range(1, last + 1):
            pal = stage / "pal" / style
            normal = _colours([pal / "front" / f"{dex}.png", pal / "back" / f"{dex}.png"])
            front_s = _colours([REPO / "assets" / style / f"{dex}_shiny.png"])
            back_s = _colours([pal / "back_shiny" / f"{dex}.png"])
            shiny = {k: front_s.get(k, 0) + back_s.get(k, 0) for k in set(front_s) | set(back_s)}
            normal = {k: c for k, c in normal.items() if c >= 3}
            shiny = {k: c for k, c in shiny.items() if c >= 3}
            only_n = sorted((k for k in normal if not _near(k, shiny)), key=lambda k: -normal[k])[:PAL_KEEP]
            only_s = sorted((k for k in shiny if not _near(k, normal)), key=lambda k: -shiny[k])[:PAL_KEEP]
            # "s": [colour, total px]; "f"/"b": px of each shiny colour on the front / back sprite
            out[style][str(dex)] = {"n": [[k, normal[k]] for k in only_n], "s": [[k, shiny[k]] for k in only_s],
                                    "f": [front_s.get(k, 0) for k in only_s], "b": [back_s.get(k, 0) for k in only_s]}
    return out


def install(stage: Path) -> None:
    shutil.copyfile(stage / "pokedex.json", REPO / "assets" / "pokedex.json")
    for key in SETS:
        dest = REPO / "assets" / key
        dest.mkdir(parents=True, exist_ok=True)
        for f in sorted((stage / key).glob("*_shiny.png")):
            shutil.copyfile(f, dest / f.name)
    print("installed into assets/")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    entries = fetch_names(stage)
    print(f"names: {len(entries)} OK (#387 {entries[386]['name']}, #649 {entries[648]['name']})")
    for key in SETS:
        fetch_set(stage, key)
    if "--install" in sys.argv:
        install(stage)
    if "--palettes" in sys.argv:
        fetch_palette_sprites(stage)
        palettes = build_palettes(stage)
        (REPO / "assets" / "palettes.json").write_text(json.dumps(palettes, separators=(",", ":")), encoding="utf-8")
        weak = [f"{st}#{d}" for st, v in palettes.items() for d, p in v.items() if len(p["n"]) < 2 or len(p["s"]) < 2]
        print(f"palettes written; {len(weak)} Pokemon/set pairs with too few unique colours to check: {weak[:15]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
