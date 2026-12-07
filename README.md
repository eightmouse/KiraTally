![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![Games](https://img.shields.io/badge/Games-Gen%203%E2%80%935%20(GBA%20%7C%20DS)-orange)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey)
[![Support me on Ko-fi](https://img.shields.io/badge/Support%20Me-Ko--fi-F16061?logo=ko-fi&logoColor=white)](https://ko-fi.com/eightmouse)

# KiraTally

A shiny hunting counter that keeps up with you. Let it watch your game and it counts every encounter or reset by itself, or press your own hotkey or controller button. It works with any emulator, and with a console shown on your PC through a capture card.

Your count is saved after every encounter, and you can always fix it by hand.

![KiraTally hunting a shiny Rayquaza](docs/screenshot.png)

> [!NOTE]
> **3.1.0** is the current version: **bonus shinies** (any Pokémon's shiny gets celebrated, not just your target's), a **shiny case** for all your finds, **target sightings** next to your encounters, and a brand-new celebration. See [What's New](#whats-new).

## Features
- **Auto-count:** show KiraTally one screen that appears once per encounter (your HP box in battle, say), and it counts each encounter once. It works with any emulator or capture-card window, even behind other windows.
- **Focus mode:** a small window with just your target, the count and how far into the odds you are. Use it beside your game or as a stream widget.

  ![Focus mode](docs/focus.png)
- **Spots your shiny:** while auto-count watches, KiraTally recognises the Pokémon you're hunting by its colours, on either side of the battle (your starter, or a wild one), and tells you when it's the shiny. You confirm, so a false alarm never lands in your finds.
- **Bonus shinies:** a shiny of any other Pokémon is saved and celebrated while your hunt keeps going.
- **Shiny case:** every shiny you've found, with encounters, time and date, a click away.

  ![Shiny case](docs/case.png)
- **Target sightings:** how many encounters were the Pokémon you want, counted on its own: *1,287 encounters · 214 Piplup seen*.
- **Found it!** celebrates your shiny with the encounters, time and luck it took, then starts a new hunt.

  ![Shiny found](docs/found.png)
- **Odds, luck and pace:** pick your odds (Gen 2–5, Gen 6+, Shiny Charm, Masuda or custom) and see how lucky your hunt has been (the share of hunters who would have it by now), encounters per hour and time spent hunting.
- **Global hotkey:** keyboard keys, combos like `Ctrl + R`, or controller buttons like `LB + RB` (XInput: Xbox and most PC pads, triggers included). It works while your game has focus.
- **Press to set:** click *Set hotkey* and press what you want. No key names to type.
- **Shiny sprite of your target:** search 649 Pokémon by name or Dex number, in the sprites of the game you're playing (Emerald, FireRed/LeafGreen, Platinum or Black/White).
- **Undo** for mistakes and resets, a count of what you added this session, and **click the count to set it by hand** (handy when you come from another counter).
- **Milestones:** every 10th, 100th and 1,000th encounter gets its own little moment.
- **16:9 and resizable:** the window keeps its shape and scales smoothly, with keep-on-top and a light or dark theme.
- **One file:** `KiraTally.exe`, nothing to install. Your data stays on your PC.

Covers Gen 1–5 (#001–#649). Pick your game in the Pokémon picker (All, RSE, FRLG, Gen 4 or Gen 5) and KiraTally shows that game's shiny sprites and checks for its colours. Gen 6+ is coming.

## Download
Get `KiraTally.exe` from [Releases](https://github.com/eightmouse/KiraTally/releases) and run it. Requires Windows 10/11 (it uses the Edge WebView2 runtime built into Windows).

## How to use
1. **Hunting:** click the Pokémon's name, type a name or Dex number, press Enter.
2. **Hotkey:** click *Set hotkey* and press a key, a combo or controller buttons. Esc cancels.
3. **Auto-count (optional):** click *Set up*, pick your game window, take a snapshot during a battle (or on the screen you reset to), and drag a box over something that looks the same every time, like your own Pokémon's HP box. Not the wild Pokémon: it changes every encounter.
4. Hunt. **−** takes one off. **↺** resets to 0, with *Undo* in case you didn't mean it.
5. When it shows up, press **Found it!**

### Auto-count tips
- Pick something that's on screen **in every battle** and never outside one. Each battle counts once, even if you fight a few turns: KiraTally waits until you've left the battle before it can count again.
- For **soft resets** (starters, legendaries), box your HP box in the battle. KiraTally also counts each reset by spotting the Pokémon itself, so resetting quickly still counts.
- **FireRed/LeafGreen starters** have no battle: take the snapshot on your starter's summary screen and box its title bar. A shiny starter is spotted right on the summary.
- The game window may be **behind** other windows, just not minimized.
- **Capture card:** pick the app that shows the console (OBS projector, the capture card's own app, ...).
- If it misses or double-counts, set it up again on a different part of the screen, or adjust *Match needed*.

## What's New
**3.1.0:** bonus shinies (any Pokémon's shiny is spotted, saved and celebrated without ending your hunt), a shiny case with all your finds, shinies announced right when they appear even in long fights, target sightings counted next to your encounters, a game choice including FireRed/LeafGreen's own sprites, milestone effects, setting the count by hand, a brand-new celebration, sprites cropped to fill their spot, and Gen 3 checked end to end. [Notes](docs/RELEASE_NOTES_3.1.0.md)

**3.0.0:** auto-count (KiraTally watches your game window and counts each encounter once) that also spots your shiny on either side of the battle, Gen 4 and 5 Pokémon with Gen 3/4/5 sprite styles, a redesigned 16:9 window with smooth animations, focus mode for streams, a Found it! celebration, and odds, luck and pace. [Notes](docs/RELEASE_NOTES_3.0.0.md)

**2.0.0:** rebuilt with a horizontal layout, press-to-set hotkeys, LT/RT triggers, more keys, search as you type, undo instead of a reset prompt, session count, keep on top, light/dark theme and a single exe. [Notes](docs/RELEASE_NOTES_2.0.0.md)

## Run from source
```powershell
python -m pip install -r requirements-gui.txt
python main.py
```

Tests (no dependencies needed):
```powershell
python -m unittest discover -s tests
```

## Build
`build_standalone.bat` runs the tests and builds `releases\<version>\KiraTally.exe` with PyInstaller, ready to attach to the GitHub release. Its working files go to a temp folder and are removed afterwards.

## Project structure
- `main.py`: launcher.
- `kiratally/core.py`: Pokédex, hotkey parsing, save file (no window, fully tested).
- `kiratally/hotkeys.py`: Windows keyboard and XInput controller polling.
- `kiratally/capture.py`: lists windows and reads a game window's picture (Windows' own PrintWindow, no extra packages).
- `kiratally/autocount.py`: compares the picked area with the saved one and counts once per encounter (fully tested).
- `kiratally/shiny.py`: spots the hunted Pokémon and its shiny colours on screen (fully tested).
- `assets/palettes.json`: each Pokémon's normal-only and shiny-only colours per sprite set, built by `tools/fetch_sprites.py --palettes`.
- `kiratally/window.py`: keeps the window 16:9 while resizing, and the smooth resize for focus mode.
- `kiratally/gui.py`: the pywebview window and the API the page calls.
- `assets/ui/index.html`: the interface.
- `assets/pokedex.json`: names, #1–649.
- `assets/gen3/`, `assets/frlg/`, `assets/gen4/`, `assets/gen5/`: shiny sprites in Emerald, FireRed/LeafGreen, Platinum and Black/White style.
- `tools/fetch_sprites.py`: downloads and checks the names and Gen 4/5 sprites from PokeAPI (developers only; the app never downloads).

Data is saved in `%APPDATA%\KiraTally\data.json`.

## Credits
Sprites and names come from [PokeAPI](https://github.com/PokeAPI). Pokémon and its sprites are © Nintendo / Creatures Inc. / GAME FREAK inc. KiraTally is a fan project and isn't affiliated with them.
