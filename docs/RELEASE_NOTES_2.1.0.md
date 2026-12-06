# KiraTally 2.1.0

**Auto-count: KiraTally can now count for you.** Point it at your game window once, and it counts every encounter or reset by itself while you play. It works with any emulator, and with consoles shown on your PC through a capture card. Your hotkey still works alongside it, and `+1`/`−` are there to fix the count by hand.

## Auto-count
Set it up in about 30 seconds: **Auto-count → Set up**.
1. Pick your game window: the emulator, or the app showing your capture card (OBS, the capture card's own app, ...).
2. In the game, go to a screen you see **once per encounter** (a wild battle) or **once per reset**, and take a snapshot.
3. Drag a box over something on that screen that **looks the same every time**, such as your own Pokémon's HP box. Don't pick the wild Pokémon: it's different every encounter.

From then on, each time that screen appears is one count.
- **Once per encounter:** it counts when the screen appears, then waits until it has been gone for a moment before it can count again. Attack animations and text boxes in the middle of a battle don't count twice.
- **Never by surprise:** if you turn it on (or open KiraTally) mid-battle, that battle isn't counted.
- **Your game window can be behind other windows,** just not minimized.
- **Live status:** *Ready* (waiting for the next encounter), *Seen* (the screen is showing), and how closely it matches right now. *Match needed* (default 80%) sets how close the match must be.
- If the game window is closed, it says so and picks the game up again when you reopen it.

## Pokémon search
- **The list fits inside the window** instead of running off the bottom.
- **It opens on the Pokémon you're hunting**, marked with a gold dot.
- **Sprites in the list**, loaded as you scroll.
- **One clear highlight** for mouse and arrow keys. Page Up/Down jump through the list.
- Dragging the list's scrollbar no longer closes it.

## Also
- Big counts (six digits and more) shrink to fit, and the buttons stay put.
- The title bar is dark from the first launch.
- A tidier side panel: the hotkey and its buttons sit on one line.
