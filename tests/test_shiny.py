import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kiratally.shiny import Look, Palettes, colours, judge, learned_background, present, spot_any_shiny  # noqa: E402

BLUE, NAVY, YELLOW = (6, 14, 28), (3, 6, 18), (30, 26, 4)          # normal-only
SKY, LILAC, GOLD = (16, 24, 30), (22, 18, 28), (31, 22, 2)          # shiny-only
GRASS, BLACK = (8, 22, 6), (0, 0, 0)                                # background / shared
LOOK = [Look("gen4", (BLUE, NAVY, YELLOW), (SKY, LILAC, GOLD))]


def frame(*cols, n=50):
    return frozenset(c for c in cols) if n >= 6 else frozenset()


class JudgeTests(unittest.TestCase):
    def test_normal_on_screen(self):
        self.assertEqual(judge(frame(GRASS, BLACK, BLUE, NAVY, YELLOW), LOOK).state, "normal")

    def test_shiny_on_screen(self):
        v = judge(frame(GRASS, BLACK, SKY, LILAC, GOLD), LOOK)
        self.assertEqual((v.state, v.style), ("shiny", "gen4"))

    def test_other_pokemon_or_map(self):
        self.assertEqual(judge(frame(GRASS, BLACK, (20, 4, 4)), LOOK).state, "absent")
        self.assertEqual(judge(frozenset(), LOOK).state, "absent")

    def test_background_colour_cannot_fake_a_shiny(self):
        # The battle background happens to contain two of the three shiny colours.
        bg = frozenset({SKY, LILAC})
        self.assertEqual(judge(frame(GRASS, SKY, LILAC, BLUE, NAVY, YELLOW), LOOK, bg).state, "normal")
        self.assertEqual(judge(frame(GRASS, SKY, LILAC), LOOK, bg).state, "absent")

    def test_needs_two_unique_colours(self):
        weak = [Look("gen4", (BLUE,), (SKY,))]
        self.assertEqual(judge(frame(SKY), weak).state, "absent")


def look(n, s, front=None, back=None):
    return Look("gen4", tuple(n), tuple(s), tuple(front or [10] * len(s)), tuple(back or []))


C = [(i, 31 - i, (i * 7) % 32) for i in range(1, 16)]  # distinct 15-bit colours
MON_A = look(C[0:3], C[3:8])       # 5 shiny-only colours
MON_B = look(C[8:10], C[10:15])    # another Pokemon
CANDIDATES = [(10, MON_A), (20, MON_B)]


class BonusTests(unittest.TestCase):
    def test_any_shiny_is_named(self):
        r = spot_any_shiny(frozenset(C[3:8] + [GRASS]), CANDIDATES)
        self.assertEqual((r.dex, r.hits), (10, 5))

    def test_nothing_shiny(self):
        self.assertIsNone(spot_any_shiny(frozenset(C[0:3] + C[8:10] + [GRASS]), CANDIDATES))
        self.assertIsNone(spot_any_shiny(frozenset(), CANDIDATES))

    def test_needs_most_of_its_colours(self):
        self.assertIsNone(spot_any_shiny(frozenset(C[3:6]), CANDIDATES), "3 of 5 isn't enough")

    def test_normal_colours_veto(self):
        # Shiny colours present, but so is most of the normal form: not a shiny.
        self.assertIsNone(spot_any_shiny(frozenset(C[0:8]), CANDIDATES))

    def test_background_and_skip(self):
        on = frozenset(C[3:8])
        self.assertIsNone(spot_any_shiny(on, CANDIDATES, background=frozenset(C[3:5])), "your own shiny at setup")
        self.assertIsNone(spot_any_shiny(on, CANDIDATES, skip=frozenset({10})), "dismissed or the hunted one")

    def test_relatives_told_apart_by_proportions(self):
        # Same shiny colours (like Ledyba and Ledian), different amounts of each.
        small = look(C[0:2], C[3:7], front=[40, 10, 10, 10])
        big = look(C[8:10], C[3:7], front=[10, 10, 10, 40])
        counts = Counter({C[3]: 160, C[4]: 40, C[5]: 40, C[6]: 40})
        r = spot_any_shiny(frozenset(C[3:7]), [(1, small), (2, big)], counts=counts)
        self.assertEqual(r.dex, 1)
        counts = Counter({C[3]: 40, C[4]: 40, C[5]: 40, C[6]: 160})
        self.assertEqual(spot_any_shiny(frozenset(C[3:7]), [(1, small), (2, big)], counts=counts).dex, 2)


class LearnedBackgroundTests(unittest.TestCase):
    def test_setup_snapshot_until_enough_encounters(self):
        setup = frozenset({SKY, GRASS})
        self.assertEqual(learned_background([{GRASS}] * 3, setup), setup)

    def test_shiny_at_setup_is_not_locked_out(self):
        # Setup happened during a shiny encounter: its colours were on screen then,
        # but not in the encounters after it, so they aren't scenery.
        history = [{GRASS, BLACK, SKY, LILAC, GOLD}] + [{GRASS, BLACK, BLUE, NAVY}] * 5
        bg = learned_background(history, frozenset({GRASS, BLACK, SKY, LILAC, GOLD}))
        self.assertTrue({GRASS, BLACK} <= bg)
        self.assertFalse({SKY, LILAC, GOLD} & bg, "the shiny seen at setup isn't scenery")
        on = frozenset({GRASS, BLACK, SKY, LILAC, GOLD})
        self.assertEqual(judge(on, LOOK, bg).state, "shiny")

    def test_your_own_shiny_partner_becomes_scenery(self):
        # A shiny you send out every battle is in every encounter: learned as scenery.
        history = [{GRASS, SKY, LILAC, GOLD, (20, 4, 4)}, {GRASS, SKY, LILAC, GOLD, (4, 20, 4)}] * 3
        bg = learned_background(history)
        self.assertTrue({SKY, LILAC, GOLD} <= bg)
        self.assertNotIn((20, 4, 4), bg)


class ColourTests(unittest.TestCase):
    def test_counts_15_bit_colours(self):
        # 8-bit values that the DS would show for the same 5-bit colour land together.
        rgb = bytes([255, 0, 8, 248, 3, 15] + [10, 10, 10] * 5)
        c = colours(rgb)
        self.assertEqual(c[(31, 0, 1)], 2)
        self.assertEqual(present(c, 3), frozenset({(1, 1, 1)}))
        self.assertIsInstance(c, Counter)


class PaletteFileTests(unittest.TestCase):
    def test_bundled_palettes(self):
        pal = Palettes.load()
        if not pal._data:
            self.skipTest("assets/palettes.json not built")
        self.assertEqual(set(pal._data), {"gen3", "frlg", "gen4", "gen5"})
        self.assertEqual({l.style for l in pal.looks(7, ("frlg",))}, {"frlg"}, "a game choice narrows the check")
        self.assertLess(len(pal.all_looks(("gen3",))), len(pal.all_looks()))
        self.assertTrue(pal.can_check(393), "Piplup")
        self.assertTrue(pal.can_check(25), "Pikachu")
        checkable = sum(pal.can_check(d) for d in range(1, 650))
        self.assertGreater(checkable, 600)


if __name__ == "__main__":
    unittest.main()
