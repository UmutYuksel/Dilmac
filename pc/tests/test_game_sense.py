"""The game recognized from the read lines (2026-12-09: the PS5's discovery answer never names the running game, and
AC Origins lines went into the GTA VI pool while GTA VI was the chosen game)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import game_sense as G  # noqa: E402
from pack import to_hashed  # noqa: E402

GTA = {f"Lucia, where is the car number {i}?": f"Lucia, {i} numaralı araba nerede?" for i in range(30)}
GTA["Let's go."] = "Hadi."
GTA["Get out of my way, man!"] = "Çekil yolumdan, adamım!"
GHOST = {f"The shogun's men are waiting at the gate {i}.": f"Şogunun adamları {i}. kapıda bekliyor." for i in range(30)}
GHOST["Let's go."] = "Gidelim."


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class IndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        (d / "gta6.json").write_text(json.dumps({"game": "Grand Theft Auto VI", "lines": GTA}), encoding="utf-8")
        hashed = to_hashed({"game": "Ghost of Yotei", "lines": GHOST})
        (d / "pool-ghost.json").write_text(json.dumps(hashed), encoding="utf-8")
        (d / "voices-x.json").write_text(json.dumps({"game": "Grand Theft Auto VI", "voices": {}}), encoding="utf-8")
        self.index = G.PackIndex.build([d])

    def tearDown(self):
        self.tmp.cleanup()

    def test_lines_of_one_game_only(self):
        self.assertEqual(self.index.game_of("Lucia, where is the car number 3?"), "grandtheftautovi")
        self.assertEqual(self.index.game_of("The shogun's men are waiting at the gate 7."), G.game_key("Ghost of Yotei"))
        self.assertIsNone(self.index.game_of("Let's go."))       # in both games: tells nothing
        self.assertIsNone(self.index.game_of("Checking for additional content..."))

    def test_short_common_lines_tell_nothing(self):
        """Only GTA VI's pack has it, but any game's script could: AC Origins must not become GTA VI from it."""
        self.assertIsNone(self.index.game_of("Get out of my way, man!"))

    def test_spacing_and_punctuation_do_not_matter(self):
        self.assertIsNone(self.index.game_of("Lucia, where is tbe car number 3?"))  # a misread word: no
        self.assertEqual(self.index.game_of("Lucia , where is the car number 3 ?"), "grandtheftautovi")

    def test_recognized_after_threshold(self):
        s = G.GameSense(self.index, "", clock=Clock())
        events = [s.note(f"Lucia, where is the car number {i}?") for i in range(G.THRESHOLD)]
        self.assertEqual(events[-1], "recognized")
        self.assertEqual((s.title, s.source, s.sure, s.pool_game), ("Grand Theft Auto VI", "lines", True,
                                                                     "Grand Theft Auto VI"))

    def test_remembered_game_is_not_sure_until_its_lines_come(self):
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=Clock())
        self.assertEqual((s.source, s.pool_game), ("remembered", ""))
        events = [s.note(f"Lucia, where is the car number {i}?") for i in range(G.THRESHOLD)]
        self.assertEqual(events[-1], "confirmed")
        self.assertEqual(s.pool_game, "Grand Theft Auto VI")

    def test_another_game_without_a_pack_stays_unknown(self):
        """GTA VI remembered, AC Origins played: its lines are in no pack, the game never becomes sure."""
        clock = Clock()
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=clock)
        for i in range(40):
            clock.t += 10
            self.assertIsNone(s.note(f"Assassin's line {i}"))
        self.assertEqual(s.pool_game, "")
        self.assertTrue(s.should_ask())
        self.assertFalse(s.should_ask())  # once

    def test_switch_to_another_game_with_a_pack(self):
        s = G.GameSense(self.index, "", clock=Clock())
        for i in range(G.THRESHOLD):
            s.note(f"Lucia, where is the car number {i}?")
        events = [s.note(f"The shogun's men are waiting at the gate {i}.") for i in range(G.THRESHOLD)]
        self.assertIn("recognized", events)
        self.assertEqual(s.title, "Ghost of Yotei")

    def test_recognized_game_without_its_lines_becomes_unsure(self):
        clock = Clock()
        s = G.GameSense(self.index, "", clock=clock)
        for i in range(G.THRESHOLD):
            s.note(f"Lucia, where is the car number {i}?")
        events = []
        for i in range(G.READ_WINDOW):
            clock.t += 5
            events.append(s.note(f"Assassin's line {i}"))
        self.assertIn("unsure", events)
        self.assertEqual(s.pool_game, "")
        self.assertEqual(s.title, "Grand Theft Auto VI")  # still loaded
        for i in range(G.THRESHOLD):
            s.note(f"Lucia, where is the car number {i}?")
        self.assertEqual(s.pool_game, "Grand Theft Auto VI")

    def test_users_choice_is_kept(self):
        s = G.GameSense(self.index, "Assassin's Creed Origins", chosen=True, clock=Clock())
        self.assertEqual(s.pool_game, "Assassin's Creed Origins")
        for i in range(G.THRESHOLD):
            self.assertIsNone(s.note(f"Lucia, where is the car number {i}?"))
        self.assertEqual(s.title, "Assassin's Creed Origins")
        s2 = G.GameSense(self.index, "", clock=Clock())
        s2.choose("Assassin's Creed Origins")
        self.assertEqual((s2.source, s2.pool_game), ("user", "Assassin's Creed Origins"))
        self.assertFalse(s2.should_ask())

    def test_ask_only_after_a_while(self):
        clock = Clock()
        s = G.GameSense(self.index, "", clock=clock)
        self.assertFalse(s.should_ask())
        clock.t = G.ASK_AFTER_S
        self.assertTrue(s.should_ask())


if __name__ == "__main__":
    unittest.main()
