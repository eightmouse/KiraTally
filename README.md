![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)
[![Support me on Ko-fi](https://img.shields.io/badge/Support%20Me-Ko--fi-F16061?logo=ko-fi&logoColor=white)](https://ko-fi.com/eightmouse)

# KiraTally

A hotkey-driven shiny counter for Pokémon hunts. Press your hotkey (keyboard or controller) and the count goes up, even while your game or emulator has focus. It works with any emulator or a console beside you.

> [!NOTE]
> **2.0.0** is the current version: a new wide window, press-to-set hotkeys, controller triggers and undo for resets. Updating from 1.x? Your count carries over. See [What's New](#whats-new).

## Download
Get `KiraTally.exe` from [Releases](https://github.com/eightmouse/KiraTally/releases) and run it. Windows 10/11 (it uses the Edge WebView2 runtime built into Windows).

## How to use
1. **Hunting:** type a name or Dex number and press Enter.
2. **Hotkey:** click *Set hotkey* and press a key, a combo (`Ctrl + R`) or controller buttons (`LB + RB`). Esc cancels.
3. Hunt. Each press adds one. **−** takes one off, **↺** resets to 0 (with *Undo*).

The pin icon keeps the window on top; the sun/moon switches theme.

## What's New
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
