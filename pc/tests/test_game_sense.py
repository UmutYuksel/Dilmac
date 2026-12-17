"""The game recognized from the read lines (2026-12-09: the PS5's discovery answer never names the running game, and
AC Origins lines went into the GTA VI pool while GTA VI was the chosen game)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_picking_the_remembered_game_makes_it_sure(self):
        s = G.GameSense(self.index, "Hogwarts Legacy", clock=Clock())  # remembered, no pack: never recognized
        self.assertEqual(s.pool_game, "")
        self.assertTrue(s.takes("Hogwarts Legacy"))
        s.choose("Hogwarts Legacy")
        self.assertEqual(s.pool_game, "Hogwarts Legacy")
        self.assertFalse(s.takes("Hogwarts Legacy"))  # already the user's pick: nothing to do
        self.assertTrue(s.takes("Grand Theft Auto VI"))
        self.assertFalse(s.takes(""))
        self.assertFalse(s.takes(None))

    def test_ask_only_after_a_while(self):
        clock = Clock()
        s = G.GameSense(self.index, "", clock=clock)
        self.assertFalse(s.should_ask())
        clock.t = G.ASK_AFTER_S
        self.assertTrue(s.should_ask())

    def test_a_pause_starts_a_new_run(self):
        clock = Clock()
        s = G.GameSense(self.index, "", clock=clock)
        clock.t = 100
        s.note("Assassin's line 1")
        clock.t = 100 + G.GAP_S - 1
        s.note("Assassin's line 2")
        self.assertEqual(s.run_since, 100)
        self.assertTrue(s.in_run(100))
        clock.t = 100 + 2 * G.GAP_S
        s.note("Lucia, where is the car number 1?")
        self.assertEqual(s.run_since, clock.t)
        self.assertFalse(s.in_run(100 + G.GAP_S - 1))
        self.assertTrue(s.in_run(clock.t - 2))  # a clip starts a moment before its line was sent


class Pool:
    def __init__(self):
        self.lines, self.clips = [], []

    def add(self, game, en, *rest):
        self.lines.append((game, en))


class Uploader:
    def __init__(self):
        self.clips = []

    def add(self, game, clip):
        self.clips.append((game, clip["file"]))


class HeldTest(unittest.TestCase):
    """The records of lines and clips read while the game is not sure get it only within the current reading run."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        (d / "gta6.json").write_text(json.dumps({"game": "Grand Theft Auto VI", "lines": GTA}), encoding="utf-8")
        self.index = G.PackIndex.build([d])
        self.clock = Clock()
        self.written: list[dict] = []
        self.pool, self.uploader = Pool(), Uploader()
        self.held = G.Held(lambda folder, name, record: self.written.append(dict(record)), self.pool, self.uploader)

    def tearDown(self):
        self.tmp.cleanup()

    def read(self, sense, text, step=3.0, clip=False):
        """A line read and sent (note), then its record made, like subtitler's log_line."""
        self.clock.t += step
        event = sense.note(text)
        item = G.HeldItem(self.clock.t, Path("."), "lines.jsonl", {"game": "", "guess": sense.title or "", "en": text},
                          pool=(text, "speech", "x"))
        self.held.add(item, sense)
        self.settle(sense, event)
        return event

    def settle(self, sense, event):
        """Like subtitler's game_event."""
        if event in ("recognized", "confirmed", "continued", "chosen") and sense.pool_game:
            self.held.settle(sense.pool_game, sense)

    def games_of(self, prefix):
        return {r["game"] for r in self.written if r["en"].startswith(prefix)}

    def test_another_games_lines_after_a_switch_do_not_go_to_the_pool(self):
        """GTA VI, ~10 min of AC Origins (no pack), GTA VI again: before, 181 AC Origins lines went to GTA VI's pool."""
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=self.clock)
        for i in range(8):
            self.read(s, f"Lucia, where is the car number {i}?")
        self.clock.t += 2 * G.GAP_S  # back to the PS5 menu, AC Origins started
        ac_events = [self.read(s, f"Assassin's long line number {i} of the game") for i in range(200)]
        unsure = ac_events.index("unsure")
        self.clock.t += 2 * G.GAP_S  # GTA VI again
        events = [self.read(s, f"Lucia, where is the car number {i}?") for i in range(10, 20)]
        self.assertIn("confirmed", events)
        self.assertEqual(len(self.written), 8 + 200 + 10)        # every record written once
        ac_records = [r for r in self.written if r["en"].startswith("Assassin")]
        # Until GTA VI turned unsure (READ_WINDOW lines without its own) they still went to it, none after.
        self.assertLess(unsure, G.READ_WINDOW)
        self.assertEqual(len([en for g, en in self.pool.lines if en.startswith("Assassin")]), unsure)
        self.assertEqual({r["game"] for r in ac_records[unsure:]}, {""})
        self.assertEqual({r.get("guess") for r in ac_records[unsure:]}, {"Grand Theft Auto VI"})
        self.assertEqual(self.games_of("Lucia"), {"Grand Theft Auto VI"})
        self.assertFalse(any("guess" in r for r in self.written if r["game"]))
        self.assertEqual(len(self.held), 0)

    def gta_heard(self):
        """GTA VI recognized from its lines, its characters' voices recognizable."""
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=self.clock)
        s.set_hears(True)
        for i in range(G.THRESHOLD):
            self.read(s, f"Lucia, where is the car number {i}?")
        self.assertEqual((s.source, s.pool_game), ("lines", "Grand Theft Auto VI"))
        return s

    def pool_of(self, prefix):
        return [g for g, en in self.pool.lines if en.startswith(prefix)]

    def test_with_the_voices_a_switch_gives_the_old_game_nothing(self):
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S  # AC Origins (no pack, no GTA VI voice)
        events = [self.read(s, f"Assassin's long line number {i} of the game") for i in range(40)]
        self.assertIn("unsure", events)
        self.assertEqual(self.pool_of("Assassin"), [])
        self.clock.t += 2 * G.GAP_S  # GTA VI again
        events = [self.read(s, f"Lucia, where is the car number {i}?") for i in range(10, 20)]
        self.assertIn("confirmed", events)
        self.assertEqual(self.games_of("Assassin"), {""})
        self.assertEqual(self.games_of("Lucia"), {"Grand Theft Auto VI"})
        self.assertEqual(len(self.held), 0)

    def test_a_new_run_of_the_same_game_goes_on_with_one_of_its_lines(self):
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S
        for i in range(6):
            self.read(s, f"Some brand new mission line number {i}")
        self.assertEqual(self.pool_of("Some brand new"), [])  # held: the run is not known to be GTA VI yet
        self.assertEqual(self.read(s, "Lucia, where is the car number 25?"), "continued")
        self.assertEqual(self.pool_of("Some brand new"), ["Grand Theft Auto VI"] * 6)
        self.read(s, "Some brand new mission line number 6")       # the rest of the run goes at once
        self.assertEqual(len(self.pool_of("Some brand new")), 7)

    def test_a_new_run_of_the_same_game_goes_on_with_its_voices(self):
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S
        for i in range(4):
            self.read(s, f"Some brand new mission line number {i}")
        self.assertIsNone(s.heard(G.RUN_VOICE_SIM - 0.05))       # a pedestrian may come this close to Jason
        self.assertIsNone(s.heard(G.RUN_VOICE_SIM + 0.1))
        event = s.heard(G.RUN_VOICE_SIM + 0.1)
        self.assertEqual(event, "continued")
        self.settle(s, event)
        self.assertEqual(self.pool_of("Some brand new"), ["Grand Theft Auto VI"] * 4)
        self.assertIsNone(s.heard(0.9))                            # once a run

    def test_a_long_mission_in_the_characters_voices_stays_the_game(self):
        """None of its lines in the pack: the voices keep it from turning unsure after READ_WINDOW lines."""
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S
        events = []
        for i in range(40):
            events.append(self.read(s, f"Some brand new mission line number {i}"))
            event = s.heard(0.7)
            self.settle(s, event)
            events.append(event)
        self.assertNotIn("unsure", events)
        self.assertEqual(len(self.pool_of("Some brand new")), 40)

    def test_voices_make_an_unsure_game_sure_again(self):
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S
        s.set_hears(False)
        events = [self.read(s, f"Some brand new mission line number {i}") for i in range(30)]
        self.assertIn("unsure", events)
        self.assertIsNone(s.heard(0.7))
        event = s.heard(0.7)
        self.assertEqual(event, "confirmed")
        self.settle(s, event)
        self.assertEqual((s.sure, s.confirmed_by), (True, "voices"))

    def test_a_run_never_shown_to_be_the_game_is_kept_from_the_pool(self):
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S
        for i in range(4):
            self.read(s, f"Some brand new mission line number {i}")
        s.heard(G.RUN_VOICE_SIM + 0.1)                             # one voice is not enough
        self.clock.t += 2 * G.GAP_S
        self.read(s, "Lucia, where is the car number 26?")         # the next run is GTA VI
        self.assertEqual(self.games_of("Some brand new"), {""})
        self.assertEqual({r.get("guess") for r in self.written if r["en"].startswith("Some")}, {"Grand Theft Auto VI"})
        self.assertEqual(self.pool_of("Some brand new"), [])
        self.assertEqual(self.pool_of("Lucia, where is the car number 26"), ["Grand Theft Auto VI"])

    def test_without_the_voices_a_new_run_is_not_held(self):
        s = self.gta_heard()
        s.set_hears(False)
        self.clock.t += 2 * G.GAP_S
        self.read(s, "Some brand new mission line number 0")
        self.assertEqual(self.pool_of("Some brand new"), ["Grand Theft Auto VI"])

    def test_losing_the_audio_lets_a_held_run_through(self):
        s = self.gta_heard()
        self.clock.t += 2 * G.GAP_S
        for i in range(3):
            self.read(s, f"Some brand new mission line number {i}")
        event = s.set_hears(False)
        self.assertEqual(event, "continued")
        self.settle(s, event)
        self.assertEqual(self.pool_of("Some brand new"), ["Grand Theft Auto VI"] * 3)
        self.assertIsNone(s.set_hears(False))

    def test_the_users_game_is_never_held(self):
        s = G.GameSense(self.index, "Grand Theft Auto VI", chosen=True, clock=self.clock)
        s.set_hears(True)
        self.read(s, "Some brand new mission line number 0")
        self.clock.t += 2 * G.GAP_S
        self.read(s, "Some brand new mission line number 1")
        self.assertEqual(len(self.pool_of("Some brand new")), 2)

    def test_lines_before_the_game_is_sure_get_it_in_the_same_run(self):
        """A new mission at the start: lines no pack has come first, then the pack's lines tell the game."""
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=self.clock)
        for i in range(30):
            self.read(s, f"Some brand new mission line number {i}")
        self.assertEqual(self.written, [])                          # held, not written without a game
        for i in range(G.THRESHOLD):
            self.read(s, f"Lucia, where is the car number {i}?")
        self.assertEqual(self.games_of("Some brand new"), {"Grand Theft Auto VI"})
        self.assertEqual(len([en for g, en in self.pool.lines if en.startswith("Some brand new")]), 30)

    def test_unknown_to_the_end_is_written_without_a_game(self):
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=self.clock)
        for i in range(5):
            self.read(s, f"Assassin's long line number {i} of the game")
        self.held.close()
        self.assertEqual(self.games_of("Assassin"), {""})
        self.assertEqual(self.pool.lines, [])

    def test_users_choice_takes_the_run(self):
        s = G.GameSense(self.index, "", clock=self.clock)
        for i in range(5):
            self.read(s, f"Assassin's long line number {i} of the game")
        s.choose("Assassin's Creed Origins")
        self.assertEqual(self.held.settle(s.pool_game, s), 5)
        self.assertEqual(self.games_of("Assassin"), {"Assassin's Creed Origins"})

    def test_clip_vectors_follow_the_records_game(self):
        s = G.GameSense(self.index, "Grand Theft Auto VI", clock=self.clock)
        self.clock.t = 10
        s.note("Some brand new mission line number 1")
        early = G.HeldItem(10, Path("."), "clips.jsonl", {"game": "", "en": "a", "file": "a.wav"})
        self.held.add(early, s)
        self.held.attach_clip(early, {"file": "a.wav"})       # vectors ready while the game is not sure: kept
        late = G.HeldItem(11, Path("."), "clips.jsonl", {"game": "", "en": "b", "file": "b.wav"})
        self.held.add(late, s)
        for i in range(G.THRESHOLD):
            self.read(s, f"Lucia, where is the car number {i}?")
        self.held.attach_clip(late, {"file": "b.wav"})        # vectors ready after the game became sure
        self.assertEqual(self.uploader.clips, [("Grand Theft Auto VI", "a.wav"), ("Grand Theft Auto VI", "b.wav")])
        lost = G.HeldItem(12, Path("."), "clips.jsonl", {"game": "", "en": "c", "file": "c.wav"})
        lost.given = ""
        self.held.attach_clip(lost, {"file": "c.wav"})        # written without a game: not uploaded
        self.assertEqual(len(self.uploader.clips), 2)

    def test_at_most_held_max(self):
        held = G.Held(lambda folder, name, record: self.written.append(dict(record)), max_items=3)
        s = G.GameSense(self.index, "", clock=self.clock)
        for i in range(5):
            self.clock.t += 1
            s.note(f"x {i}")
            held.add(G.HeldItem(self.clock.t, Path("."), "l", {"game": "", "en": f"x {i}"}), s)
        self.assertEqual(len(held), 3)
        self.assertEqual([r["en"] for r in self.written], ["x 0", "x 1"])


class PendingRecordsTest(unittest.TestCase):
    def test_lines_without_a_game_are_no_games_pending_lines(self):
        import pack_tool

        with tempfile.TemporaryDirectory() as d:
            rows = [{"t": "2026-12-09T10:00:00", "game": "Grand Theft Auto VI", "en": "gta"},
                    {"t": "2026-12-09T10:00:01", "game": "", "en": "unknown"},
                    {"t": "2026-12-09T10:00:02", "game": "GTA 6", "en": "alias"},
                    {"t": "2026-12-09T10:00:03", "game": "Assassin's Creed Origins", "en": "ac"},
                    {"t": "2026-12-09T10:00:04", "game": "", "guess": "Grand Theft Auto VI", "en": "new mission"},
                    {"t": "2026-12-09T10:00:05", "game": "", "guess": "Assassin's Creed Origins", "en": "ac unsure"}]
            (Path(d) / "2026-12-09.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            with mock.patch.object(pack_tool.paths, "LINES_DIR", Path(d)):
                self.assertEqual([r["en"] for r in pack_tool.from_records("Grand Theft Auto VI", ["GTA 6"])],
                                 ["gta", "alias", "new mission"])
                self.assertEqual(len(pack_tool.from_records("")), 6)


if __name__ == "__main__":
    unittest.main()
