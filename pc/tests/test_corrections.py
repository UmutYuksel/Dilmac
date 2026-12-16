"""The player's corrections (corrections.py, Pack.override, pack_tool fixes)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import corrections  # noqa: E402
import pack_server  # noqa: E402
import pack_tool  # noqa: E402
import subtitler as A  # noqa: E402
from pack import Pack, to_hashed  # noqa: E402


class Clean(unittest.TestCase):
    def test_speaker_name_and_label_are_cut(self):
        fix = corrections.clean("LUCIA: You holdin'?", "Lucia: Tutunuyor musun?", "Lucia: Üstünde mal var mı?")
        self.assertEqual(fix, {"key": "youholdin", "en": "You holdin'?", "shown": "Tutunuyor musun?",
                               "tr": "Üstünde mal var mı?"})

    def test_plain_line_keeps_a_colon_in_the_translation(self):
        fix = corrections.clean("Listen to me.", "Dinle beni.", "Bak: dinle beni.")
        self.assertEqual(fix["tr"], "Bak: dinle beni.")

    def test_nothing_to_correct(self):
        self.assertIsNone(corrections.clean("We go.", "Gidiyoruz.", "Gidiyoruz."))       # unchanged
        self.assertIsNone(corrections.clean("Ok", "Tamam", "Peki"))                       # too short a line
        self.assertIsNone(corrections.clean("Name\nAge", "Ad\nYaş", "İsim\nYaş"))          # a table
        self.assertIsNone(corrections.clean("We go now.", "Gidiyoruz.", "   "))            # empty

    def test_whitespace_and_length(self):
        fix = corrections.clean("We go now.", "Gidiyoruz.", "  Hadi\n  gidelim  " + "x" * 600)
        self.assertTrue(fix["tr"].startswith("Hadi gidelim x"))
        self.assertEqual(len(fix["tr"]), corrections.MAX_TR)


class LocalFile(unittest.TestCase):
    def test_correction_wins_over_every_pack_and_replaces_its_older_self(self):
        with tempfile.TemporaryDirectory() as d:
            fixes_dir, packs_dir = Path(d) / "corrections", Path(d) / "packs"
            packs_dir.mkdir()
            (packs_dir / "gta6.json").write_text(json.dumps(to_hashed(
                {"game": "Grand Theft Auto VI", "lines": {"You holdin'?": "Tutunuyor musun?", "We go.": "Gidiyoruz."}})),
                encoding="utf-8")
            game = "Grand Theft Auto VI"
            corrections.save_local(game, corrections.clean("You holdin'?", "Tutunuyor musun?", "Mal var mı?"), fixes_dir)
            f = corrections.save_local(game, corrections.clean("You holdin'?", "Mal var mı?", "Üstünde mal var mı?"),
                                       fixes_dir)
            self.assertEqual(f.name, "duzeltmeler-grand-theft-auto-vi.json")
            self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["lines"], {"You holdin'?": "Üstünde mal var mı?"})
            p = Pack.load(game, dirs=[fixes_dir, packs_dir])
        self.assertEqual(p.lookup("You holdin'?"), "Üstünde mal var mı?")
        self.assertEqual(p.lookup("We go."), "Gidiyoruz.")


class Override(unittest.TestCase):
    def test_exact_line_plain_and_hashed(self):
        p = Pack("G", {"We need to go now.": "Hemen gitmeliyiz."})
        p.add_hashed(to_hashed({"game": "G", "lines": {"Lose the cops first.": "Önce polisi ekle."}}))
        p.override("We need to go now.", "Hemen gitmemiz lazım.")
        p.override("Lose the cops first.", "Önce polisten kurtul.")
        p.override("A brand new line here.", "Yepyeni bir satır.")
        self.assertEqual(p.lookup("We need to go now."), "Hemen gitmemiz lazım.")
        self.assertEqual(p.lookup("Lose the cops first."), "Önce polisten kurtul.")
        self.assertEqual(p.lookup("A brand new line here."), "Yepyeni bir satır.")

    def test_a_line_found_loosely_is_not_replaced(self):
        p = Pack("G", {"We need to go right now, Jason.": "Hemen gitmeliyiz Jason."})
        p.override("We need to go right now, Jasan.", "Yanlış satır.")  # a misread: added on its own, not replacing
        self.assertEqual(p.lookup("We need to go right now, Jason."), "Hemen gitmeliyiz Jason.")


class Queue(unittest.TestCase):
    def test_sent_ones_leave_the_queue_failed_ones_stay(self):
        cfg = {"pack_secret": "s" * 32, "share_lines": True}
        fix1 = corrections.clean("You holdin'?", "Tutunuyor musun?", "Mal var mı?")
        fix2 = corrections.clean("We go now.", "Gidiyoruz.", "Hadi gidelim.")
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "fix-queue.json"
            corrections.enqueue("Grand Theft Auto VI", fix1, q)
            corrections.enqueue("Grand Theft Auto VI", {**fix1, "tr": "Üstünde mal var mı?"}, q)  # replaces the first
            corrections.enqueue("Hogwarts Legacy", fix2, q)
            self.assertEqual(len(json.loads(q.read_text(encoding="utf-8"))), 2)
            calls = []

            def post(cfg_, game, fixes):
                calls.append((game, fixes))
                if game == "Hogwarts Legacy":
                    raise pack_server.ServerError("HTTP 404")
                return len(fixes)

            with mock.patch.object(pack_server, "post_fixes", post):
                self.assertEqual(corrections.flush(cfg, log=lambda *_: None, queue_file=q), 1)
                self.assertEqual(calls[0], ("Grand Theft Auto VI", [{"key": "youholdin", "en": "You holdin'?",
                                                                     "shown": "Tutunuyor musun?",
                                                                     "tr": "Üstünde mal var mı?"}]))
                left = json.loads(q.read_text(encoding="utf-8"))
                self.assertEqual([x["game"] for x in left], ["Hogwarts Legacy"])
                calls.clear()
                self.assertEqual(corrections.flush({**cfg, "share_lines": False}, queue_file=q), 0)
                self.assertEqual(calls, [])  # sharing off: nothing goes


class Review(unittest.TestCase):
    def test_grouped_per_line_most_suggested_first(self):
        rows = [
            {"id": 1, "key": "wego", "en": "We go.", "shown": "Gidiyoruz.", "tr": "Hadi.", "trusted": 0},
            {"id": 2, "key": "youholdin", "en": "You holdin'?", "shown": "Tutunuyor musun?", "tr": "Mal var mı?",
             "trusted": 0},
            {"id": 3, "key": "youholdin", "en": "You holdin'?", "shown": "Tutunuyor musun?", "tr": "Mal var mı?",
             "trusted": 1},
            {"id": 4, "key": "youholdin", "en": "You holdin'?", "shown": "Tutunuyor musun?", "tr": "Üstünde ne var?",
             "trusted": 0},
        ]
        out = pack_tool.review_fixes(rows, Pack("G", {"You holdin'?": "Tutunuyor musun?"}))
        self.assertEqual([f["en"] for f in out], ["You holdin'?", "We go."])
        self.assertEqual(out[0]["ids"], [2, 3, 4])
        self.assertEqual(out[0]["current"], "Tutunuyor musun?")
        self.assertEqual(out[0]["suggestions"][0], {"tr": "Mal var mı?", "n": 2, "trusted": True})
        self.assertIsNone(out[1]["current"])


class Control(unittest.TestCase):
    def test_fixes_are_taken_once(self):
        c = A.RunControl()
        c.correct("G", "We go.", "Hadi.")
        self.assertEqual(c.take_fixes(), [("G", "We go.", "Hadi.")])
        self.assertEqual(c.take_fixes(), [])


if __name__ == "__main__":
    unittest.main()
