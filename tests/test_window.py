import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kiratally.window import WMSZ_BOTTOM, WMSZ_BOTTOMRIGHT, WMSZ_LEFT, WMSZ_TOPLEFT, fit_rect  # noqa: E402

FRAME = (16, 39)  # typical Windows border + title bar


def client(rect):
    return rect[2] - rect[0] - FRAME[0], rect[3] - rect[1] - FRAME[1]


class FitRectTests(unittest.TestCase):
    def test_corner_drag_keeps_16_9(self):
        r = fit_rect(WMSZ_BOTTOMRIGHT, (100, 100, 100 + 1200 + 16, 100 + 500 + 39), FRAME, 640)
        self.assertEqual(client(r), (1200, 675))
        self.assertEqual(r[:2], (100, 100), "top-left stays put")

    def test_bottom_edge_drives_width(self):
        r = fit_rect(WMSZ_BOTTOM, (0, 0, 976, 720 + 39), FRAME, 640)
        self.assertEqual(client(r), (1280, 720))

    def test_left_and_top_edges_move_that_side(self):
        r = fit_rect(WMSZ_LEFT, (0, 0, 816, 600), FRAME, 640)
        self.assertEqual(client(r), (800, 450))
        self.assertEqual(r[2], 816, "right side stays put")
        r = fit_rect(WMSZ_TOPLEFT, (0, 0, 816, 600), FRAME, 640)
        self.assertEqual((r[2], r[3]), (816, 600), "bottom-right stays put")

    def test_minimum_width(self):
        self.assertEqual(client(fit_rect(WMSZ_BOTTOMRIGHT, (0, 0, 200, 200), FRAME, 640)), (640, 360))


if __name__ == "__main__":
    unittest.main()
