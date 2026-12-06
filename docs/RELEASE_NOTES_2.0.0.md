# KiraTally 2.0.0

**A new, wide window and a much easier hotkey.** KiraTally is rebuilt on the same base as KiraPatch: a native window with a modern interface, light and dark themes, and a single `KiraTally.exe`.

## New
- **Horizontal layout:** your shiny target on the left, the count front and centre, Pokémon and hotkey on the right. Fits beside an emulator.
- **Press to set the hotkey:** click *Set hotkey* and press what you want: a key, a combo like `Ctrl + R`, or controller buttons like `LB + RB`. No more typing key names.
- **Controller triggers:** `LT` / `RT` (`L2` / `R2`) can now be part of a hotkey.
- **More keys:** arrows, numpad, Home/End, Page Up/Down, punctuation and F1–F24.
- **Search as you type:** by name or Dex number, with arrow keys and Enter. Typing in the search box never counts as a hotkey press.
- **Undo a reset:** Reset no longer asks "are you sure?". It shows *Undo* for ten seconds instead.
- **This session:** how many you've added since opening the app, and when the hunt started.
- **Keep on top** (pin icon) and **light / dark theme**, both remembered.
- **Report a bug** opens a pre-filled GitHub issue. Nothing is sent without you.

## Changed
- Your count is now saved in `%APPDATA%\KiraTally\data.json`, written safely so a crash can't wipe it.
- One file to download: `KiraTally.exe`, no folder.

## Updating from 1.x
Your count, Pokémon and hotkey carry over automatically: keep `kira_data.json` next to the new exe the first time you open it. The old file is only read, never changed.
