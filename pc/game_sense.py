"""Which game is being played, from the lines read on screen.

The PS5 does not say which game runs: its discovery answer has empty running-app-name / running-app-titleid fields,
on the home screen and in a game alike (tested on 2026-12-09 with GTA VI and AC Origins). So the game is recognized from
the subtitles: a line that is in only one game's packs points to that game, and when READ_WINDOW recent lines hold
THRESHOLD such lines of one game, that game is being played. A game that stops getting its own lines while another
game's lines come in is dropped (the player switched to a game without a pack).

Until the game is known for sure (recognized from the lines, chosen by the user or answered when asked) the lines are
not given to the shared pool under any game: a game remembered from the last session may not be the one being played.
They are held (Held) and get the game once it is sure, but only those of the current reading run: switching games on
the PS5 leaves a pause of more than GAP_S without subtitles, so a line read before such a pause may be another game's
(2026-12-09: GTA VI, then AC Origins without a pack, then GTA VI again gave 181 AC Origins lines to the GTA VI pool).

A game recognized from the lines is checked again in every reading run when the game's voices can be heard: the run's
lines and clips are held until the run shows it is still that game (one of its pack's lines, or RUN_VOICES lines in the
voice of one of its characters). Before, a switch to a game without a pack was noticed only after ~20 lines ("unsure"),
and those lines went to the old game's pool. Without the voices the check is not made: on 2026-11-24..26 (GTA VI, its
lines left out of the pack run by run, as a player meets a mission the first time) the pack's lines alone confirmed only
49% of the lines, with the voices 84%.
"""
from __future__ import annotations

import collections
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import paths
import textutil as M
from pack import HASHED, line_hash

READ_WINDOW = 20      # recent lines looked at
THRESHOLD = 5         # of them in one game's packs only: that game
STALE_S = 60.0        # the recognized game had no line of its own for this long...
OTHER_VOTES = 3       # ...and this many lines of another game came: it is dropped
ASK_AFTER_S = 120.0   # the game still unknown this long after the start: the user is asked once
OCR_MIN = 8           # the OCR key is used from this length (a short piece could be any game's)
GAP_S = 60.0          # no line read this long: a new reading run (a game switch always makes such a pause)
RUN_SLACK_S = 10.0    # a clip starts a moment before its line was sent: this much before the run still counts
HELD_MAX = 3000       # held lines and clips at most; the oldest is written without a game beyond it
RUN_VOICES = 2        # lines in a character's voice that keep the game in a new reading run...
RUN_VOICE_SIM = 0.5   # ...each at least this close (the recognizer's own bar, 0.42, claims ~5% of pedestrians)
# Only a line this long tells the game: "Let's go.", "Hey girls!", "What are you doing?" are in every game's script, so
# with GTA VI the only game with a pack, AC Origins' common lines would make it GTA VI.
MIN_WORDS, MIN_CHARS = 5, 24


def game_key(title: str) -> str:
    return M.text_key(title)


@dataclass
class PackIndex:
    """line hash -> the only game whose packs have the line (lines of several games are left out)."""
    games: dict[str, str] = field(default_factory=dict)    # game key -> title
    lines: dict[str, str] = field(default_factory=dict)    # line hash -> game key

    @classmethod
    def build(cls, dirs: list[Path] | None = None) -> "PackIndex":
        owners: dict[str, set[str]] = collections.defaultdict(set)
        games: dict[str, str] = {}
        for d in paths.pack_dirs() if dirs is None else dirs:
            for f in sorted(d.glob("*.json")):
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                title = str(data.get("game") or "").strip()
                gk = game_key(title)
                if not gk or not isinstance(data, dict):
                    continue
                hashes: set[str] = set()
                if data.get("format") == HASHED:
                    hashes.update(data.get("h") or {})
                    hashes.update(data.get("o") or {})
                for en in data.get("lines") or {}:
                    if not isinstance(en, str):
                        continue
                    k = M.text_key(en)
                    if k:
                        hashes.add(line_hash(k))
                    ok = M.ocr_key(en)
                    if len(ok) >= OCR_MIN:
                        hashes.add(line_hash(ok))
                if hashes:
                    games.setdefault(gk, title)
                    for h in hashes:
                        owners[h].add(gk)
        return cls(games, {h: next(iter(g)) for h, g in owners.items() if len(g) == 1})

    def game_of(self, text: str) -> str | None:
        """The game key of a read line when only one game's packs have it; None otherwise (and for a short, common
        line)."""
        k = M.text_key(text)
        if len(k) < MIN_CHARS or len(M.normalize_text(text).split()) < MIN_WORDS:
            return None
        g = self.lines.get(line_hash(k))
        if g is None:
            ok = M.ocr_key(text)
            if len(ok) >= OCR_MIN:
                g = self.lines.get(line_hash(ok))
        return g

    def title(self, key: str | None) -> str | None:
        return self.games.get(key) if key else None


class GameSense:
    """The game of this translation session. note() each read line; it returns what changed:
    "recognized" (a game is known now, or another one), "confirmed" (the remembered game was right), "continued" (a
    new reading run is still the recognized game), "unsure" (the game recognized from the lines got none of its lines
    for a while: maybe another game without a pack is played now; it stays loaded but its lines are held back from the
    pool), "dropped" (another game's lines come instead) or None. heard() does the same for a line said in the voice
    of one of the game's characters.

    source: where the game comes from: "user" (chosen; never changed by the lines), "lines" (recognized), "remembered"
    (the last session's game, not sure yet) or None (unknown).

    hears: the game's voices can be recognized (the app sets it while the game audio comes and the recognizer has
    profiles); only then is a game recognized from the lines checked again in each reading run."""

    def __init__(self, index: PackIndex, game: str = "", chosen: bool = False, clock=time.monotonic):
        self.index = index
        self.clock = clock
        self.started = clock()
        self.recent: collections.deque[str | None] = collections.deque(maxlen=READ_WINDOW)
        self.key = game_key(game) or None
        self.title = (game or "").strip() or None
        self.source = None if self.key is None else "user" if chosen else "remembered"
        self.sure = self.source == "user"
        self.own_at = self.started
        self.others: collections.Counter[str] = collections.Counter()
        self.asked = False
        self.last_note: float | None = None
        self.run_since = self.started   # when the current reading run began (see in_run)
        self.hears = False
        self.run_ok = True              # the current reading run is known to be the game (see pool_game)
        self.run_voices = 0
        self.confirmed_by = ""          # what made the game sure last: "lines" or "voices"

    def note(self, text: str) -> str | None:
        now = self.clock()
        if self.last_note is None or now - self.last_note >= GAP_S:
            self.run_since = now
            # A pause long enough for a game switch: a recognized game is checked again (with the voices to tell).
            self.run_ok, self.run_voices = not (self.hears and self.source == "lines"), 0
        self.last_note = now
        if self.source == "user":
            return None
        g = self.index.game_of(text)
        self.recent.append(g)
        if g is not None and g == self.key:
            self.own_at = now
            self.others.clear()
            if not self.sure and self.recent.count(g) >= THRESHOLD:
                self.sure, self.source, self.run_ok, self.confirmed_by = True, "lines", True, "lines"
                return "confirmed"
            if self.sure and not self.run_ok:
                self.run_ok = True
                return "continued"
            return None
        if g is not None and self.recent.count(g) >= THRESHOLD:
            self.key, self.title, self.sure, self.source = g, self.index.title(g) or g, True, "lines"
            self.own_at = now
            self.others.clear()
            self.run_ok = True
            return "recognized"
        if self.key is None:
            return None
        stale = now - self.own_at >= STALE_S
        if g is not None:
            self.others[g] += 1
            if stale and self.others[g] >= OTHER_VOTES:
                self.key = self.title = self.source = None
                self.sure = False
                self.others.clear()
                return "dropped"
        if (self.sure and stale and len(self.recent) == READ_WINDOW
                and self.key not in self.recent):
            self.sure = False
            return "unsure"
        return None

    def set_hears(self, on: bool) -> str | None:
        """The game audio comes and the recognizer has profiles (on), or not. Without the voices a reading run waiting
        for them is let through as before the check ("continued")."""
        self.hears = on
        if not on and self.sure and not self.run_ok:
            self.run_ok = True
            return "continued"
        return None

    def heard(self, similarity: float) -> str | None:
        """A line said in the voice of one of the loaded game's characters (the recognizer's speaker()). From RUN_VOICES
        such lines in a reading run on, each counts like one of the game's pack lines: it keeps the game in the run
        ("continued"), makes a game that turned unsure sure again ("confirmed"), and keeps a mission none of whose
        lines is in the pack from turning the game unsure after READ_WINDOW lines (found in review of PR #3)."""
        if self.key is None or self.source == "user" or similarity < RUN_VOICE_SIM:
            return None
        self.run_voices += 1
        if self.run_voices < RUN_VOICES:
            return None
        self.own_at = self.clock()
        self.others.clear()
        if not self.sure:
            self.sure, self.source, self.run_ok, self.confirmed_by = True, "lines", True, "voices"
            return "confirmed"
        if not self.run_ok:
            self.run_ok = True
            return "continued"
        return None

    def choose(self, title: str) -> None:
        """The user said which game it is (asked, or picked on the main screen): kept for the session."""
        self.title = title.strip() or None
        self.key = game_key(title) or None
        self.source = "user" if self.key else None
        self.sure = self.key is not None
        self.run_ok = True
        self.own_at = self.clock()
        self.others.clear()
        self.asked = True

    def takes(self, title: str | None) -> bool:
        """The user's pick changes something: another game, or the loaded game not sure yet. (2026-12-12: picking the
        game remembered from the last session, Hogwarts Legacy without a pack, was ignored as "the same game", so it
        never became sure and none of its lines went to the pool.)"""
        return bool(title and title.strip()) and (game_key(title) != self.key or self.source != "user")

    def should_ask(self) -> bool:
        """Once a session: the game is not known for sure ASK_AFTER_S after the start."""
        if self.asked or self.sure or self.clock() - self.started < ASK_AFTER_S:
            return False
        self.asked = True
        return True

    def in_run(self, seen: float) -> bool:
        """A line first seen at `seen` (clock time) belongs to the current reading run: no pause of GAP_S since, so no
        game switch either."""
        return seen >= self.run_since - RUN_SLACK_S

    @property
    def pool_game(self) -> str:
        """The game the shared pool gets the lines under: only a game known for sure, in this reading run too."""
        return self.title if self.sure and self.title and self.run_ok else ""


@dataclass
class HeldItem:
    """A read line (pc/lines/<day>.jsonl) or a saved clip (voices/clips.jsonl) whose record gets the game once it is
    sure. pool: (en, track, source) for the shared pool; clip: the clip's voice vectors for the clip uploader."""
    seen: float                     # clock time the line was first seen
    folder: Path
    filename: str
    record: dict
    pool: tuple | None = None
    clip: dict | None = None
    given: str | None = None        # the game the record was written with ("" none); None while held


class Held:
    """The records of lines and clips read while the game is not sure. Each is written once: with the game when it
    becomes sure and the item is of the current reading run, without a game (and kept from the pool) otherwise.
    write(folder, filename, record) appends one JSON line."""

    def __init__(self, write, line_pool=None, clip_uploader=None, log=lambda s: None, max_items: int = HELD_MAX):
        self.write, self.line_pool, self.clip_uploader, self.log = write, line_pool, clip_uploader, log
        self.max_items = max_items
        self.items: list[HeldItem] = []

    def __len__(self) -> int:
        return len(self.items)

    def add(self, item: HeldItem, sense: GameSense) -> None:
        """A new line or clip: written at once while the game is sure, held otherwise."""
        if sense.pool_game:
            self._give(item, sense.pool_game)
            return
        self.prune(sense)
        if not sense.in_run(item.seen):
            self._give(item, "")
            return
        if len(self.items) >= self.max_items:
            self._give(self.items.pop(0), "")
        self.items.append(item)

    def attach_clip(self, item: HeldItem, clip: dict | None) -> None:
        """The clip's voice vectors, computed after the record was made: uploaded with the game the record got."""
        if not clip:
            return
        if item.given is None:
            item.clip = clip
        elif item.given and self.clip_uploader is not None:
            self.clip_uploader.add(item.given, clip)

    def prune(self, sense: GameSense) -> None:
        """Items read before the current run are written without a game: another game may have been played then."""
        old = [it for it in self.items if not sense.in_run(it.seen)]
        if not old:
            return
        self.items = [it for it in self.items if sense.in_run(it.seen)]
        for it in old:
            self._give(it, "")
        lines = sum(it.pool is not None for it in old)
        if lines:
            self.log(f"Oyunu doğrulanamayan {lines} satır havuza gönderilmedi: o sırada başka bir oyun "
                     "oynanmış olabilir.")

    def settle(self, game: str, sense: GameSense) -> int:
        """The game is sure now: the current run's items get it. Returns how many lines went to the pool."""
        self.prune(sense)
        items, self.items = self.items, []
        for it in items:
            self._give(it, game)
        return sum(it.pool is not None for it in items) if game else 0

    def close(self) -> None:
        """The session ends with the game unknown: what is held is written without a game."""
        items, self.items = self.items, []
        for it in items:
            self._give(it, "")

    def _give(self, item: HeldItem, game: str) -> None:
        item.given = game
        item.record["game"] = game
        if game or not item.record.get("guess"):
            # "guess" (the game loaded when the line was read) stays only on a record without a game: pack_tool
            # pending offers such a line for that game only, where the maintainer checks it by its scene.
            item.record.pop("guess", None)
        self.write(item.folder, item.filename, item.record)
        if not game:
            return
        if item.pool is not None and self.line_pool is not None:
            self.line_pool.add(game, *item.pool)
        if item.clip and self.clip_uploader is not None:
            self.clip_uploader.add(game, item.clip)
