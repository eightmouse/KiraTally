import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kiratally.core import (  # noqa: E402
    PAD_BITS,
    Find,
    Hunt,
    Pokedex,
    State,
    Store,
    binding_from_pad_mask,
    game_from_title,
    chance_by_now,
    generation,
    keyboard_binding,
    parse_binding,
)


class PokedexTests(unittest.TestCase):
    def setUp(self):
        self.dex = Pokedex.load()

    def test_gen_1_to_5(self):
        self.assertEqual(len(self.dex.entries), 649)
        self.assertEqual([p.dex for p in self.dex.entries], list(range(1, 650)))
        self.assertEqual(self.dex.get(25).name, "Pikachu")
        self.assertEqual(self.dex.get(387).name, "Turtwig")
        self.assertEqual(self.dex.get(649).name, "Genesect")

    def test_special_names(self):
        self.assertEqual(self.dex.get(122).name, "Mr. Mime")
        self.assertEqual(self.dex.get(29).name, "Nidoran♀")
        self.assertEqual(self.dex.get(250).name, "Ho-Oh")
        self.assertEqual(self.dex.get(439).name, "Mime Jr.")
        self.assertEqual(self.dex.get(474).name, "Porygon-Z")

    def test_generation(self):
        self.assertEqual([generation(d) for d in (1, 151, 152, 386, 387, 493, 494, 649)], [1, 1, 2, 3, 4, 4, 5, 5])

    def test_every_pokemon_has_a_sprite_in_every_style(self):
        for style in ("auto", "gen3", "frlg", "gen4", "gen5"):
            missing = [p.dex for p in self.dex.entries if self.dex.sprite_path(p.dex, style) is None]
            self.assertEqual(missing, [], style)

    def test_style_choice_and_fallback(self):
        def folder(dex, style):
            return self.dex.sprite_path(dex, style).parent.name
        self.assertEqual(folder(25, "auto"), "gen3")
        self.assertEqual(folder(445, "auto"), "gen4")
        self.assertEqual(folder(643, "auto"), "gen5")
        self.assertEqual(folder(25, "gen4"), "gen4")
        self.assertEqual(folder(25, "gen5"), "gen5")
        self.assertEqual(folder(445, "gen3"), "gen4", "no Gen 3 sprite: its own era instead")
        self.assertEqual(folder(643, "gen4"), "gen5")

    def test_game_from_emulator_title(self):
        self.assertEqual(game_from_title("mGBA - POKEMON LEAF (1147 fps) - 0.10.5"), "frlg")
        self.assertEqual(game_from_title("mGBA - POKEMON FIRE - 0.10.5"), "frlg")
        self.assertEqual(game_from_title("mGBA - POKEMON EMER (60 fps) - 0.10.5"), "rse")
        self.assertEqual(game_from_title("DeSmuME - POKEMON PL"), "gen4")
        self.assertIsNone(game_from_title("[60/60] melonDS 1.1"), "melonDS doesn't say")
        self.assertIsNone(game_from_title("Claude"))

    def test_frlg_sprites(self):
        self.assertEqual(self.dex.sprite_path(7, "frlg").parent.name, "frlg")
        self.assertEqual(self.dex.sprite_path(400, "frlg").parent.name, "gen4", "not in FRLG: its own era instead")

    def test_game_choice_and_old_setting(self):
        self.assertEqual(State.from_dict({"hunts": [], "game": "frlg"}).game, "frlg")
        self.assertEqual(State.from_dict({"hunts": [], "game": "gen9"}).game, "all")
        # 3.0 saved a sprite style instead: it carries over
        self.assertEqual(State.from_dict({"hunts": [], "sprite_style": "auto"}).game, "all")
        self.assertEqual(State.from_dict({"hunts": [], "sprite_style": "gen3"}).game, "rse")
        self.assertEqual(State.from_dict({"hunts": [], "sprite_style": "gen4"}).game, "gen4")


class BindingTests(unittest.TestCase):
    def test_keyboard_round_trip_and_order(self):
        b = parse_binding("R+Shift+ctrl")
        self.assertEqual(b.kind, "keyboard")
        self.assertEqual(b.text, "ctrl+shift+r")
        self.assertEqual(b.labels, ["Ctrl", "Shift", "R"])
        self.assertEqual(parse_binding(b.text), b)

    def test_aliases(self):
        self.assertEqual(parse_binding("control+escape").text, "ctrl+esc")

    def test_empty_is_none(self):
        self.assertIsNone(parse_binding(""))
        self.assertIsNone(parse_binding("   "))

    def test_bad_key(self):
        with self.assertRaises(ValueError):
            parse_binding("ctrl+nope")

    def test_controller_legacy_tokens(self):
        # 1.x saved strings like these
        self.assertEqual(parse_binding("pad:rb").text, "pad:rb")
        self.assertEqual(parse_binding("pad:r1+cross").text, "pad:rb+a")
        self.assertEqual(parse_binding("pad:button0").text, "pad:a")
        self.assertEqual(parse_binding("pad:dpad_up").labels, ["D-pad ↑"])

    def test_controller_mask_and_triggers(self):
        b = parse_binding("pad:lt+rt")
        self.assertEqual(b.pad_mask, PAD_BITS["lt"] | PAD_BITS["rt"])
        self.assertEqual(binding_from_pad_mask(b.pad_mask), b)

    def test_capture_result_dedupes(self):
        self.assertEqual(keyboard_binding(["r", "ctrl", "r"]).text, "ctrl+r")


class HuntMathTests(unittest.TestCase):
    def test_chance_by_now(self):
        self.assertAlmostEqual(chance_by_now(8192, 8192), 0.632, places=3)
        self.assertEqual(chance_by_now(0, 8192), 0.0)
        self.assertEqual(chance_by_now(1, 1), 1.0)

    def test_hunting_time_skips_breaks(self):
        h = Hunt()
        h.add_time(20)
        h.add_time(3600)  # a break
        h.add_time(-1)
        self.assertEqual(h.seconds, 20)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_start(self):
        state = Store(self.dir, legacy=self.dir / "missing.json").load()
        self.assertEqual(state.hunt.count, 0)
        self.assertEqual(state.hunt.dex, 1)
        self.assertEqual(state.hotkey, "")

    def test_migrates_1x_file(self):
        legacy = self.dir / "kira_data.json"
        legacy.write_text(json.dumps({"count": 412, "sprite_path": "x", "dex": 252, "hotkey": "pad:r1"}))
        store = Store(self.dir / "new", legacy=legacy)
        state = store.load()
        self.assertEqual((state.hunt.dex, state.hunt.count, state.hotkey), (252, 412, "pad:rb"))
        store.save(state)
        self.assertTrue(store.path.exists())
        self.assertTrue(legacy.exists(), "the 1.x file is left alone")

    def test_new_file_wins_over_legacy(self):
        legacy = self.dir / "kira_data.json"
        legacy.write_text(json.dumps({"count": 5, "dex": 1}))
        store = Store(self.dir, legacy=legacy)
        state = State(hunts=[Hunt(dex=7, count=99)], hotkey="ctrl+r", theme="light", on_top=True)
        store.save(state)
        again = store.load()
        self.assertEqual((again.hunt.dex, again.hunt.count, again.hotkey, again.theme, again.on_top), (7, 99, "ctrl+r", "light", True))

    def test_bad_values_are_cleaned(self):
        path = self.dir / "data.json"
        path.write_text(json.dumps({"hunts": [{"dex": 3, "count": -4}], "hotkey": "ctrl+???", "theme": "pink", "active": 9}))
        state = Store(self.dir, legacy=self.dir / "none").load()
        self.assertEqual(state.hunt.count, 0)
        self.assertEqual(state.hotkey, "")
        self.assertIsNone(state.theme)
        self.assertEqual(state.active, 0)

    def test_new_fields_round_trip(self):
        store = Store(self.dir, legacy=self.dir / "none")
        state = State(hunts=[Hunt(dex=384, count=10, odds=4096, seconds=125.5)], focus=True, width=1280, focus_width=400)
        state.finds.append(Find(dex=25, count=999, seconds=3600))
        store.save(state)
        again = store.load()
        self.assertEqual(again.hunt, state.hunt)
        self.assertEqual(again.finds, state.finds)
        self.assertEqual((again.focus, again.width, again.focus_width), (True, 1280, 400))

    def test_sightings_and_bonus_finds_round_trip(self):
        store = Store(self.dir, legacy=self.dir / "none")
        state = State(hunts=[Hunt(dex=393, count=50, sightings=7)])
        state.finds.append(Find(dex=396, count=50, seconds=10, bonus=True, during=393))
        store.save(state)
        again = store.load()
        self.assertEqual(again.hunt.sightings, 7)
        self.assertTrue(again.finds[0].bonus)
        self.assertEqual(again.finds[0].during, 393)
        self.assertFalse(Find.from_dict({"dex": 1, "count": 2, "seconds": 3}).bonus, "older finds aren't bonus")

    def test_odds_and_time_are_cleaned(self):
        h = Hunt.from_dict({"dex": 1, "count": 3, "odds": "abc", "seconds": -5})
        self.assertEqual((h.odds, h.seconds), (8192, 0.0))

    def test_corrupt_file_falls_back(self):
        (self.dir / "data.json").write_text("{not json")
        self.assertEqual(Store(self.dir, legacy=self.dir / "none").load().hunt.count, 0)


if __name__ == "__main__":
    unittest.main()
