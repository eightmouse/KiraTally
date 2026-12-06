# KiraTally 3.0.0

**KiraTally now counts for you, spots your shiny, covers Gen 1–5, and has a whole new look.** Point it at your game window once, and it counts every encounter or reset by itself while you play. It works with any emulator, and with consoles shown on your PC through a capture card. Your hotkey still works alongside it, and `+1`/`−` fix the count by hand.

## Auto-count
Set it up in about 30 seconds: **Auto-count → Set up**.
1. Pick your game window: the emulator, or the app showing your capture card (OBS, the capture card's own app, ...).
2. In the game, go to a screen you see **once per encounter** (a wild battle) or **once per reset**, and take a snapshot.
3. Drag a box over something on that screen that **looks the same every time**, such as your own Pokémon's HP box. Don't pick the wild Pokémon: it's different every encounter.

From then on, each encounter counts once.
- **Once per battle, however long it takes:** after counting, it waits until you've actually left the battle (the whole screen has changed) before it can count again. Picking moves, a bouncing HP box (Gen 4), attack animations and "Got away safely!" don't count twice.
- **Never by surprise:** if you turn it on (or open KiraTally) mid-battle, that battle isn't counted.
- **Your game window can be behind other windows,** just not minimized.
- **Live status:** *Ready* (waiting for the next encounter), *Seen*, *Waiting for the battle to end*, and how closely it matches right now. *Match needed* (default 80%) sets how close the match must be.
- If the game window is closed, it says so and picks the game up again when you reopen it.

## Spots your shiny
While auto-count watches, KiraTally also looks for the Pokémon you're hunting, by its own colours, anywhere in the battle:
- **On your side or theirs:** a starter you just picked (back sprite) and a wild one (front sprite) are recognised the same way. There's nothing to set: it simply looks for that Pokémon.
- **Shiny spotted!** When its shiny colours show up, auto-count stops and KiraTally asks you to check your game. *Yes, it's shiny!* saves the find and celebrates. *No, keep counting* carries on, so a false alarm never lands in your finds.
- **Fast resets count too:** spotting the Pokémon itself counts the encounter, so resetting a starter before your HP box even slides in still counts.
- The status shows what it sees, for example *Piplup spotted · not shiny*.

## Gen 4 and 5
- **649 Pokémon:** everything from Bulbasaur to Genesect, with shiny sprites for all of them.
- **Sprite style to match your game:** in the Pokémon picker, choose *Auto* (each Pokémon in its own era's style), *Gen 3* (Emerald), *Gen 4* (Platinum) or *Gen 5* (Black/White). A Pokémon newer than the chosen style shows in its own era's style.

## A new look
- **Redesigned window** with everything in one glance: your target and the count in a big card, your odds and pace beside it, and how you're counting below.
- **16:9 and resizable:** drag any edge and the window keeps its shape, with everything scaling smoothly. It looks the same at any size, so screenshots look good too.
- **Smooth everywhere:** the count rolls up, the sprite hops on every encounter, and menus and screens fade and slide in.

## Focus mode
Click the focus icon (top right) for a small window with just your shiny target, the count and how far into the odds you are. It's handy beside a game, or as a **widget for streams** (capture the window in OBS). Hover to see +1/−, *Found it!* and the way back. Double-click also returns to the full window. Each mode remembers its own size.

## Found it!
When the shiny shows up, press **Found it!**: a celebration with your shiny, how many encounters it took and how long. Auto-count stops so the number stays put. Then start a new hunt from 0, or keep counting. The shinies you find are tallied at the bottom of the window.

## Odds, luck and pace
- **Luck:** the share of hunters who would have found it by this many encounters, with a bar. Every encounter is still its own roll at the same odds, so this tells you how lucky your hunt has been, not that the next one is more likely.
- **Odds:** 1/8192 (Gen 2–5), 1/4096 (Gen 6+), Shiny Charm, Masuda (with or without the charm), or any custom odds (for example a patched game). It also shows how far past the odds you are.
- **This session and pace:** encounters since you opened KiraTally, encounters per hour, and total time spent hunting. Breaks don't count.

## Pokémon search
- Click the Pokémon's name to change it. The list opens on the Pokémon you're hunting, with sprites, and fits in the window.
- One clear highlight for mouse and arrow keys. Page Up/Down jump through the list.

## Also
- Big counts (six digits and more) shrink to fit.
- The title bar is dark from the first launch.
