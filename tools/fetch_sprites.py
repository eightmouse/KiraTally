#!/usr/bin/env python3
"""Fetch Pokedex names and shiny sprites from PokeAPI's public repositories.

Run once by a developer when adding Pokemon; the app itself never downloads.

    python tools/fetch_sprites.py STAGING_DIR [--install]

Everything is downloaded into STAGING_DIR first and checked (real PNGs of the
expected size, every name present). With --install the checked files are
copied into assets/:

    assets/pokedex.json                 [{"dex": 1, "name": "Bulbasaur"}, ...]  #1-649
    assets/gen4/<dex>_shiny.png         Platinum shiny front sprites, #1-493 (80x80)
    assets/gen5/<dex>_shiny.png         Black/White shiny front sprites, #1-649 (96x96)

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
}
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
