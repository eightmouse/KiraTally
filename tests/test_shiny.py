import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kiratally.shiny import Look, Palettes, colours, judge, present  # noqa: E402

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
        self.assertEqual(set(pal._data), {"gen3", "gen4", "gen5"})
        self.assertTrue(pal.can_check(393), "Piplup")
        self.assertTrue(pal.can_check(25), "Pikachu")
        checkable = sum(pal.can_check(d) for d in range(1, 650))
        self.assertGreater(checkable, 600)


if __name__ == "__main__":
    unittest.main()
