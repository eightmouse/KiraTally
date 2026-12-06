![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey)
[![Support me on Ko-fi](https://img.shields.io/badge/Support%20Me-Ko--fi-F16061?logo=ko-fi&logoColor=white)](https://ko-fi.com/eightmouse)

# KiraTally

A shiny hunting counter that stays out of your way. Pick one key, combo or controller button, and KiraTally counts every reset or encounter in the background while you play, whether that's on an emulator or on a console next to you.

It only counts when you press, so there are no false positives from screen reading. Your count is saved after every press.

![KiraTally hunting a shiny Rayquaza](docs/screenshot.png)

> [!NOTE]
> **2.0.1** is the current version: a cleaner Pokémon search that fits the window, with sprites in the list. See [What's New](#whats-new).

## Features
- **Global hotkey:** keyboard keys, combos like `Ctrl + R`, or controller buttons like `LB + RB` (XInput: Xbox and most PC pads, triggers included). It works while your game has focus.
- **Press to set:** click *Set hotkey* and press what you want. No key names to type.
- **Shiny sprite of your target:** search by name or Dex number.
- **Undo** for mistakes and resets, and a count of what you added this session.
- **Fits beside your game:** a wide, compact window, with keep-on-top and light or dark theme.
- **One file:** `KiraTally.exe`, nothing to install. Your data stays on your PC.

Currently covers the Gen 3 Pokédex (#001–#386). The full National Dex is coming next.

## Download
Get `KiraTally.exe` from [Releases](https://github.com/eightmouse/KiraTally/releases) and run it. Requires Windows 10/11 (it uses the Edge WebView2 runtime built into Windows).

## How to use
1. **Hunting:** click the search box, type a name or Dex number, press Enter.
2. **Hotkey:** click *Set hotkey* and press a key, a combo or controller buttons. Esc cancels.
3. Hunt. Each press adds one. **−** takes one off. **↺** resets to 0, with *Undo* in case you didn't mean it.

## What's New
**2.0.1:** the Pokémon list fits inside the window, opens on your current target, shows each Pokémon's sprite, and has a clearer highlight that follows the mouse and arrow keys. Large counts shrink to fit. The title bar is dark from the first launch. [Notes](docs/RELEASE_NOTES_2.0.1.md)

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
`build_standalone.bat` runs the tests, builds `dist\KiraTally.exe` with PyInstaller, and keeps a copy as `releases\KiraTally-<version>.exe`.

## Project structure
- `main.py`: launcher.
- `kiratally/core.py`: Pokédex, hotkey parsing, save file (no window, fully tested).
- `kiratally/hotkeys.py`: Windows keyboard and XInput controller polling.
- `kiratally/gui.py`: the pywebview window and the API the page calls.
- `assets/ui/index.html`: the interface.
- `assets/gen3/`: shiny sprites and names.

Data is saved in `%APPDATA%\KiraTally\data.json`.
