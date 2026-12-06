import sys
import unittest
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import base64  # noqa: E402

from kiratally.autocount import SAMPLE_BYTES, SAMPLE_H, SAMPLE_W, Detector, Trigger, contrast, pick_window, shifted_similarity, similarity  # noqa: E402

Win = namedtuple("Win", "hwnd title process")


def run(detector, frames, step=0.1, start=0.0):
    """frames: scores (legacy) or (area, whole-window) pairs, one per step. Returns how many counts."""
    total = 0
    for i, f in enumerate(frames):
        area, scene = f if isinstance(f, tuple) else (f, None)
        total += detector.update(start + i * step, area, scene)
    return total


def box_image(dy=0, w=SAMPLE_W, h=SAMPLE_H):
    """A light box with a dark border and a 'text' bar, moved down by dy cells."""
    px = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            yy = y - dy
            if 4 <= yy <= 26 and 2 <= x <= 29:
                v = 30 if yy in (4, 26) or x in (2, 29) else (60 if 10 <= yy <= 13 and 6 <= x <= 20 else 230)
            else:
                v = 120
            px[(y * w + x) * 3:(y * w + x) * 3 + 3] = bytes((v, v, v))
    return bytes(px)


class SimilarityTests(unittest.TestCase):
    def test_identical_and_noise(self):
        a = bytes(range(256)) * 12
        self.assertEqual(similarity(a, a), 1.0)
        noisy = bytes(min(255, x + 2) for x in a)
        self.assertGreater(similarity(a, noisy), 0.95)

    def test_different(self):
        self.assertEqual(similarity(b"\x00" * 300, b"\xff" * 300), 0.0)
        self.assertEqual(similarity(b"\x00" * 3, b"\x00" * 6), 0.0)
        self.assertEqual(similarity(b"", b""), 0.0)


class ShiftTests(unittest.TestCase):
    def test_bouncing_box_still_matches(self):
        ref = box_image(0)
        self.assertLess(similarity(ref, box_image(2)), 0.8, "a plain compare loses a moved box")
        self.assertGreater(shifted_similarity(ref, box_image(2)), 0.9)
        self.assertGreater(shifted_similarity(ref, box_image(-3)), 0.9)

    def test_changed_details_cost_little(self):
        # Same HP box, but the HP numbers / gender symbol differ (another reset).
        ref = box_image(0)
        other = bytearray(ref)
        for y in range(16, 20):
            for x in range(18, 27):
                other[(y * SAMPLE_W + x) * 3:(y * SAMPLE_W + x) * 3 + 3] = bytes((40, 40, 40))
        averaged, cells = similarity(ref, bytes(other)), shifted_similarity(ref, bytes(other))
        self.assertGreater(cells, 0.95)
        self.assertLess(1 - cells, (1 - averaged) / 2, "changed digits cost far less than with averaging")

    def test_changed_details_and_bounce(self):
        ref = box_image(0)
        moved = bytearray(box_image(2))
        for y in range(18, 22):
            for x in range(18, 27):
                moved[(y * SAMPLE_W + x) * 3:(y * SAMPLE_W + x) * 3 + 3] = bytes((40, 40, 40))
        self.assertLess(similarity(ref, bytes(moved)), 0.8)
        self.assertGreater(shifted_similarity(ref, bytes(moved)), 0.9)

    def test_black_fade_does_not_match(self):
        self.assertLess(shifted_similarity(box_image(0), bytes(SAMPLE_BYTES)), 0.5)

    def test_something_else_does_not_match(self):
        self.assertLess(shifted_similarity(box_image(0), bytes([120]) * SAMPLE_BYTES), 0.5)
        self.assertEqual(shifted_similarity(b"", b""), 0.0)


class SceneDetectorTests(unittest.TestCase):
    """With the whole-window check: re-arm only after the game left the screen."""

    BATTLE = (0.97, 0.9)
    MENU_BOUNCE = (0.3, 0.85)  # area lost (box moving), but still the battle screen
    MAP = (0.1, 0.2)

    def test_bounce_then_run_counts_once(self):
        d = Detector(threshold=0.8)
        frames = ([self.MAP] * 10 + [self.BATTLE] * 10 + [self.MENU_BOUNCE] * 40 + [self.BATTLE] * 10) * 3 + [self.MAP] * 10
        self.assertEqual(run(d, frames), 3)

    def test_quick_encounters_still_count(self):
        d = Detector(threshold=0.8)
        frames = ([self.MAP] * 8 + [self.BATTLE] * 10) * 4
        self.assertEqual(run(d, frames), 4)

    def test_waits_for_the_battle_to_end(self):
        d = Detector(threshold=0.8)
        run(d, [self.MAP] * 10 + [self.BATTLE] * 5 + [self.MENU_BOUNCE] * 5)
        self.assertTrue(d.waiting_to_leave)

    def test_gives_up_waiting_eventually(self):
        d = Detector(threshold=0.8, max_wait=3.0)
        frames = [self.MAP] * 10 + [self.BATTLE] * 5 + [self.MENU_BOUNCE] * 35 + [self.BATTLE] * 5
        self.assertEqual(run(d, frames), 2)


class DetectorTests(unittest.TestCase):
    """Setups saved before the whole-window snapshot: re-arm after the area is gone a while."""
    def test_one_count_per_appearance(self):
        d = Detector(threshold=0.8, legacy_min_gone=1.5)
        overworld, battle = [0.1] * 20, [0.97] * 30
        self.assertEqual(run(d, overworld + battle + overworld + battle + overworld), 2)

    def test_not_counted_if_already_showing_at_start(self):
        d = Detector(threshold=0.8, legacy_min_gone=1.5)
        self.assertEqual(run(d, [0.97] * 30), 0)
        self.assertEqual(run(d, [0.97] * 30 + [0.1] * 20 + [0.97] * 10), 1)

    def test_flicker_inside_battle_does_not_recount(self):
        # Gone for less than min_gone (an attack animation, a text box) -> same battle.
        d = Detector(threshold=0.8, legacy_min_gone=1.5)
        frames = [0.1] * 20 + [0.97] * 10 + [0.2] * 5 + [0.97] * 10 + [0.1] * 20 + [0.97] * 10
        self.assertEqual(run(d, frames), 2)

    def test_a_single_matching_frame_is_ignored(self):
        d = Detector(threshold=0.8, min_present=0.25)
        self.assertEqual(run(d, [0.1] * 20 + [0.97] + [0.1] * 20), 0)

    def test_reset_disarms(self):
        d = Detector(threshold=0.8, legacy_min_gone=1.5)
        run(d, [0.1] * 20)
        self.assertTrue(d.armed)
        d.reset()
        self.assertFalse(d.armed)


class PlainBoxTests(unittest.TestCase):
    """A box that's all one colour (e.g. snapped during a fade) matches every
    fade-to-black: it must never be used."""

    def test_contrast(self):
        self.assertEqual(contrast(bytes(SAMPLE_BYTES)), 0.0)
        self.assertGreater(contrast(box_image()), 30)

    def test_black_saved_setup_is_switched_off(self):
        black = base64.b64encode(bytes(SAMPLE_BYTES)).decode()
        t = Trigger.from_dict({"process": "melonDS.exe", "reference": black, "scene": black, "enabled": True})
        self.assertFalse(t.ready)
        self.assertFalse(t.enabled)
        self.assertEqual(t.scene, b"", "a black whole-window snapshot isn't used either")

    def test_good_setup_stays_on(self):
        t = Trigger.from_dict({"process": "melonDS.exe", "reference": base64.b64encode(box_image()).decode(), "enabled": True})
        self.assertTrue(t.ready and t.enabled)


class TriggerTests(unittest.TestCase):
    def test_round_trip(self):
        t = Trigger("mGBA.exe", "mGBA - Emerald", (0.5, 0.6, 0.4, 0.2), box_image(), 85, True, bytes(range(256)) * 12)
        self.assertEqual(Trigger.from_dict(t.to_dict()), t)
        self.assertTrue(t.ready)

    def test_bad_data(self):
        self.assertFalse(Trigger.from_dict(None).ready)
        t = Trigger.from_dict({"process": "x.exe", "reference": "not base64!", "enabled": True})
        self.assertFalse(t.ready)
        self.assertFalse(t.enabled)
        t = Trigger.from_dict({"process": "x.exe", "reference": "AAAA", "enabled": True, "threshold": 5})
        self.assertFalse(t.enabled, "wrong reference size can't be enabled")
        self.assertEqual(t.threshold, 50)

    def test_pick_window(self):
        t = Trigger(process="mGBA.exe", title="mGBA - Pokemon Emerald")
        wins = [Win(1, "Notes", "notepad.exe"), Win(2, "mGBA - Pokemon Emerald (59 fps)", "mGBA.exe")]
        self.assertEqual(pick_window(wins, t).hwnd, 2, "same program, title changed")
        wins.append(Win(3, "mGBA - Pokemon Emerald", "mGBA.exe"))
        self.assertEqual(pick_window(wins, t).hwnd, 3, "exact match preferred")
        self.assertIsNone(pick_window([Win(1, "Notes", "notepad.exe")], t))


if __name__ == "__main__":
    unittest.main()
