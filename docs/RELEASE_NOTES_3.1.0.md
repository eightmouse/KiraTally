# KiraTally 3.1.0

**Every shiny gets its moment now, not just the one you're hunting.** And KiraTally tells you how often your target actually shows up.

## Bonus shinies
While auto-count watches, KiraTally now looks out for a shiny of **any** Pokémon, not only your target.
- A shiny Starly while you hunt Piplup? **Bonus shiny!** It gets its own celebration, in aqua, and your hunt keeps going: the count and auto-count carry on.
- It's **saved to your finds straight away** and the celebration fades by itself after 5 seconds (hover to hold it). Got it wrong? **Not shiny** takes it back out, and KiraTally won't bring that Pokémon up again this session.
- It's careful: it needs most of that Pokémon's shiny colours on screen, almost none of its normal ones, and the same answer three times in a row. Tested on 13,500 simulated battles made from the real sprites: 1 false alarm in 4,500 battles with nothing shiny (before the three-in-a-row check), 96% of wild shinies caught and named right.
- Your own shiny partner standing in every battle isn't news: colours on screen when you set up auto-count never count.

## Target sightings
In wild hunts you meet lots of Pokémon, but how often was it the one you want? KiraTally now counts that too, on its own: **1,287 encounters · 214 Piplup seen**. Every encounter still counts towards your total (each one is its own shiny roll); the sightings are shown alongside, in the main window, in focus mode and when you find it.

## Shiny case
Click **"N shinies found"** at the bottom of the window to open your shiny case: every find as a card, newest first, with its sprite, encounters, hunting time and date. Bonus shinies are tagged and remember what you were hunting at the time. Remove one with its ✕ (with Undo).

## Spotted while it's happening
The shiny check now keeps running for the whole encounter. Before, a busy fight (your HP box moving, attack animations) could pause it, so a shiny might only be announced when the fight was over, and a bonus shiny in a long fight could be missed. Now it's announced within a second or two of the Pokémon appearing.
- **Fast-forward friendly:** the screen is checked 4 times a second, so even at high emulator speed, with battles on screen for under half a second, every encounter counts and your target is seen.
- **A shiny on screen at setup no longer hides that Pokémon's shiny later.** KiraTally learns what the scenery is from your recent encounters (colours that are there almost every time, like the battle background or your own Pokémon) instead of trusting a single snapshot.

## A real celebration
Finding your shiny now looks the part:
- Your shiny is revealed from a silhouette with a flash, a shine sweeps across it, and the in-game ring of shiny sparkles bursts around it.
- Stars rain down, and your stats count up: encounters, hunting time, how lucky you were, and how many times you saw your target.
- *Shiny spotted?* (waiting for you to check your game), *Shiny found!* and *Bonus shiny!* each have their own look, over a holographic, sparkling background. Your target gets the full show (a burst of stars, a flash and a shake); a bonus shiny is a calmer, aqua moment.
- **In focus mode** it's a clean card that fits the widget: your shiny beside its name and one short line, with the buttons appearing when you hover.

## Pick your game
The sprite switch in the Pokémon picker is now a **game** switch: **All · RSE · FRLG · Gen 4 · Gen 5**. It sets the sprites you see, which Pokémon the picker offers (#1–386 for Gen 3, up to #493 for Gen 4) and which colours the shiny check looks for, so bonus shinies are named more reliably. **All** shows Black/White sprites and checks every game, so it works out on its own which one you're playing. Your 3.0 setting carries over.
- **Set for you:** when your emulator shows the game in its title (mGBA does: "POKEMON LEAF", "POKEMON EMER"), KiraTally picks the game by itself.
- **Your target is never missed:** whatever game is picked, the Pokémon you're hunting is checked against every game's colours. The game choice only narrows bonus shinies.

## FireRed and LeafGreen
FireRed/LeafGreen redrew many sprites, the Kanto starters especially: a shiny Squirtle shares just 1 of its 8 shiny colours with Emerald's. KiraTally now has FireRed/LeafGreen's own sprites, to show and to check. For starter resets there's no battle: take the auto-count snapshot on your starter's **summary** screen and box its title bar. Each reset counts, and a shiny starter is spotted right there on the summary.

## Milestones
Every 10th encounter, a gold shine sweeps across the count. Every 100th, it springs up in gold with a burst of sparkles. Every 1,000th, it turns holographic, with a big burst of stars and a *1,000 encounters!* badge. In focus mode too.

## Set the count by hand
Coming from another counter, or need to fix a number? Click the count, type the new one and press **Enter** (**Esc** cancels). A pencil shows up when you hover it, and a toast offers **Undo**. Your hotkey doesn't count while you type.

## Also
- **New hunt, auto-count stays on:** finding your shiny pauses auto-count while you check; starting a new hunt switches it back on. Not set up yet? A small reminder under the count takes you there.
- **Sprites fill their spot:** Platinum and Black/White sprites have a lot of empty space around the Pokémon, so they looked small. They're now cropped to the Pokémon and scaled up with crisp pixels everywhere: main window, focus mode and celebrations.
- **Gen 3 checked:** starter resets (Mudkip after the first battle, Squirtle on the FireRed summary screen), wild hunts, bonus and target shinies, all tested with the real sprites at mGBA's 3× size, alongside Platinum and Black/White.
