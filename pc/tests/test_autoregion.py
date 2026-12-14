import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import autoregion as A  # noqa: E402

ROW = 0.03  # one subtitle row, share of the picture


def sub(top: float, rows: int = 1, x: float = 0.3, w: float = 0.4):
    return ((x, top, w, rows * ROW + (rows - 1) * 0.014), ROW)


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class AutoRegionTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.a = A.AutoRegion(clock=self.clock)

    def feed(self, *subs, n=1):
        for _ in range(n):
            self.a.observe(list(subs), list(subs))
        return self.a.observe([], [])  # a quiet frame: the band may narrow now

    def test_starts_wide(self):
        self.assertEqual(self.a.region, A.SEARCH)
        self.assertTrue(self.a.wide)

    def test_narrows_after_a_few_clean_subtitles(self):
        self.assertIsNone(self.feed(sub(0.86), n=A.MIN_SAMPLES - 1))  # not enough yet
        new = self.feed(sub(0.86))
        self.assertAlmostEqual(new["top"], 0.86 - A.ROOM_ROWS * ROW, places=3)
        self.assertAlmostEqual(new["top"] + new["height"], A.SEARCH["top"] + A.SEARCH["height"], places=3)  # bottom stays
        self.assertFalse(self.a.wide)

    def test_never_narrows_while_text_is_on_screen(self):
        for _ in range(A.MIN_SAMPLES + 3):
            self.assertIsNone(self.a.observe([sub(0.86)], [sub(0.86)]))
        self.assertTrue(self.a.wide)

    def test_overflow_widens_at_once(self):
        """GTA: a three-row subtitle reaches above the band learned from one- and two-row ones."""
        self.feed(sub(0.86), n=A.MIN_SAMPLES)
        top = self.a.region["top"]
        tall = sub(top + 0.005, rows=3)  # its top row is at the band's edge: a fourth row above may be cut
        self.assertEqual(self.a.observe([], [tall]), A.SEARCH)
        # it is learned while wide, and the band settles above it
        new = self.feed(tall)
        self.assertLess(new["top"], top)

    def test_off_center_text_is_not_learned(self):
        """A phone message or a sign at the side must not pull the band up."""
        self.feed(sub(0.86), n=A.MIN_SAMPLES)
        top = self.a.region["top"]
        self.a.observe([sub(top + 0.1, x=0.02, w=0.2)], [])
        self.assertIsNone(self.a.observe([], []))
        self.assertEqual(self.a.region["top"], top)

    def test_unclean_text_does_not_teach(self):
        for _ in range(A.MIN_SAMPLES + 2):
            self.a.observe([], [sub(0.86)])
        self.assertIsNone(self.a.observe([], []))

    def test_long_quiet_spell_widens(self):
        self.feed(sub(0.86), n=A.MIN_SAMPLES)
        self.assertFalse(self.a.wide)
        self.clock.t += A.QUIET_SECONDS + 1
        self.assertEqual(self.a.observe([], []), A.SEARCH)
        # and does not narrow again before a new subtitle is seen
        self.assertIsNone(self.a.observe([], []))

    def test_saved_band_is_used_and_still_checked(self):
        a = A.AutoRegion({"left": 0.04, "top": 0.78, "width": 0.92, "height": 0.2}, clock=self.clock)
        self.assertFalse(a.wide)
        self.assertEqual(a.observe([], [sub(0.785)]), A.SEARCH)  # a subtitle at its edge: wide again

    def test_bad_saved_band_is_ignored(self):
        for bad in [None, {}, {"left": 0.04, "top": 0.2, "width": 0.92, "height": 0.2}, {"top": "x"}]:
            self.assertTrue(A.AutoRegion(bad).wide, bad)

    def test_top_limit_keeps_the_search_off_the_middle(self):
        """2026-12-15, GTA VI: after a quiet spell the band widened to the middle of the picture and button prompts there
        were read as subtitles. With the game's speech_top the widest band starts there."""
        a = A.AutoRegion(clock=self.clock, top_limit=0.68)
        self.assertEqual(a.region["top"], 0.68)
        self.assertAlmostEqual(a.region["top"] + a.region["height"], A.SEARCH["top"] + A.SEARCH["height"], places=3)
        self.assertTrue(a.wide)
        for _ in range(A.MIN_SAMPLES):
            a.observe([sub(0.52)], [sub(0.52)])  # a centered prompt above the limit is not learned
        self.assertIsNone(a.observe([], []))
        for _ in range(A.MIN_SAMPLES):
            a.observe([sub(0.82)], [sub(0.82)])
        self.assertAlmostEqual(a.observe([], [])["top"], 0.82 - A.ROOM_ROWS * ROW, places=3)
        self.clock.t += A.QUIET_SECONDS + 1
        self.assertEqual(a.observe([], [])["top"], 0.68)  # a quiet spell widens only down to the limit

    def test_saved_band_above_the_limit_is_ignored(self):
        a = A.AutoRegion({"left": 0.04, "top": 0.59, "width": 0.92, "height": 0.39}, clock=self.clock, top_limit=0.68)
        self.assertEqual(a.region["top"], 0.68)

    def test_bad_top_limit_is_the_usual_search(self):
        for bad in [0, -1, 0.3, 0.98, 1.5]:
            self.assertEqual(A.AutoRegion(top_limit=bad).region, A.SEARCH, bad)

    def test_save_and_load_per_game(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "regions.json"
            self.assertIsNone(A.load(f, "gta"))
            A.save(f, "gta", {"left": 0.04, "top": 0.77, "width": 0.92, "height": 0.21})
            A.save(f, "hogwarts", {"left": 0.04, "top": 0.8, "width": 0.92, "height": 0.18})
            self.assertEqual(A.load(f, "gta")["top"], 0.77)
            self.assertEqual(A.load(f, "hogwarts")["top"], 0.8)
            f.write_text("not json", encoding="utf-8")
            self.assertIsNone(A.load(f, "gta"))


if __name__ == "__main__":
    unittest.main()
