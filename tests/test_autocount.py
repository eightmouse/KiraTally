import sys
import unittest
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kiratally.autocount import SAMPLE_BYTES, Detector, Trigger, pick_window, similarity  # noqa: E402

Win = namedtuple("Win", "hwnd title process")


def run(detector, frames, step=0.1):
    """frames: list of scores, one per step. Returns how many counts."""
    return sum(detector.update(i * step, s) for i, s in enumerate(frames))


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


class DetectorTests(unittest.TestCase):
    def test_one_count_per_appearance(self):
        d = Detector(threshold=0.8)
        overworld, battle = [0.1] * 20, [0.97] * 30
        self.assertEqual(run(d, overworld + battle + overworld + battle + overworld), 2)

    def test_not_counted_if_already_showing_at_start(self):
        d = Detector(threshold=0.8)
        self.assertEqual(run(d, [0.97] * 30), 0)
        self.assertEqual(run(d, [0.97] * 30 + [0.1] * 20 + [0.97] * 10), 1)

    def test_flicker_inside_battle_does_not_recount(self):
        # Gone for less than min_gone (an attack animation, a text box) -> same battle.
        d = Detector(threshold=0.8, min_gone=1.5)
        frames = [0.1] * 20 + [0.97] * 10 + [0.2] * 5 + [0.97] * 10 + [0.1] * 20 + [0.97] * 10
        self.assertEqual(run(d, frames), 2)

    def test_a_single_matching_frame_is_ignored(self):
        d = Detector(threshold=0.8, min_present=0.25)
        self.assertEqual(run(d, [0.1] * 20 + [0.97] + [0.1] * 20), 0)

    def test_reset_disarms(self):
        d = Detector(threshold=0.8)
        run(d, [0.1] * 20)
        self.assertTrue(d.armed)
        d.reset()
        self.assertFalse(d.armed)


class TriggerTests(unittest.TestCase):
    def test_round_trip(self):
        t = Trigger("mGBA.exe", "mGBA - Emerald", (0.5, 0.6, 0.4, 0.2), bytes(SAMPLE_BYTES), 85, True)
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
