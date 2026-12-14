"""Finding the subtitle area by itself ("region_mode": "auto", the default).

A fixed box breaks when a game shows a longer subtitle (a third row reaches above the box) or puts its subtitles a bit
higher. In auto mode reading starts on a wide band of the lower picture (SEARCH). Once a few clean, centered subtitles
were read, the band's top comes down to just above the highest one, with room for two more rows: less to read, fewer
stray texts. The band's bottom never moves up, so objective text under the subtitles is never cut.

- A subtitle reaching the band's top edge widens the band at once (the rows above it would be cut).
- A long quiet spell widens it too (another game, another layout).
- The band narrows only on a frame with no text, so a subtitle on screen is never cut.
The learned band is kept per game (regions.json) and checked again every session.

A game whose subtitles never start above some height (the glossary's "speech_top") gets a lower search band: GTA VI
shows button prompts ("HAND OVER BAG"), place names and signs in the middle of the picture, and in the old wide band
they were read and their translation was put there (2026-12-15).

Pure logic, no screen or OCR: tests in tests/test_autoregion.py.
"""
from __future__ import annotations

import json
import statistics
import time
from collections import deque
from pathlib import Path

SEARCH = {"left": 0.04, "top": 0.50, "width": 0.92, "height": 0.48}
MIN_SAMPLES = 5        # clean subtitles needed before the band narrows
KEEP = 60              # subtitles remembered (the highest of them sets the top)
ROOM_ROWS = 2.5        # room above the highest subtitle, in rows
EDGE_ROWS = 0.6        # a subtitle closer than this to the top edge widens the band
CENTER_TOL = 0.12      # a subtitle's center is at most this far from the picture's center
MIN_GAIN = 0.05        # narrow only if the band gets at least this much shorter
QUIET_SECONDS = 90.0


def _bottom(r: dict) -> float:
    return r["top"] + r["height"]


def _valid(r) -> bool:
    try:
        return (isinstance(r, dict) and 0 <= float(r["left"]) < 1 and 0 <= float(r["top"]) < 1
                and 0 < float(r["width"]) <= 1 and 0 < float(r["height"]) <= 1)
    except (KeyError, TypeError, ValueError):
        return False


def search_band(top_limit: float = 0.0) -> dict:
    """The widest band read: SEARCH, its top lowered to top_limit (the highest a subtitle of the game starts) if given."""
    if not 0 < top_limit < _bottom(SEARCH) or top_limit <= SEARCH["top"]:
        return dict(SEARCH)
    return {**SEARCH, "top": round(top_limit, 4), "height": round(_bottom(SEARCH) - top_limit, 4)}


class AutoRegion:
    def __init__(self, saved: dict | None = None, clock=time.monotonic, top_limit: float = 0.0):
        self.clock = clock
        self.search = search_band(top_limit)
        self.region = dict(self.search)
        if _valid(saved) and self.search["top"] <= float(saved["top"]) < _bottom(SEARCH):
            self.region["top"] = round(float(saved["top"]), 4)
            self.region["height"] = round(_bottom(SEARCH) - self.region["top"], 4)
        self.samples: deque[tuple[float, float]] = deque(maxlen=KEEP)  # (top, row height), shares of the picture
        self.new_samples = 0  # since the band last widened
        self.last_text = clock()

    @property
    def wide(self) -> bool:
        return self.region["top"] <= self.search["top"] + 1e-6

    def _widen(self) -> dict:
        self.region = dict(self.search)
        self.new_samples = 0
        return dict(self.region)

    def observe(self, clean: list[tuple[tuple, float]], seen: list[tuple[tuple, float]]) -> dict | None:
        """One frame. clean: (bbox, row height) of the clean subtitles read; seen: of every subtitle read (clean or
        not). Boxes are (x, y, w, h) shares of the picture. Returns the new region if it changed, else None."""
        now = self.clock()
        if seen:
            self.last_text = now
        # 1. A subtitle at the top edge: rows above it may be cut off.
        if not self.wide:
            for (x, y, w, h), row in seen:
                if y - self.region["top"] < EDGE_ROWS * max(row, 0.01):
                    return self._widen()
        if not seen and not self.wide and now - self.last_text > QUIET_SECONDS:
            self.last_text = now
            return self._widen()
        for (x, y, w, h), row in clean:
            if abs(x + w / 2 - 0.5) <= CENTER_TOL and row > 0 and y >= self.search["top"]:
                self.samples.append((y, row))
                self.new_samples += 1
        # 2. Narrow, on a frame with no text (nothing on screen gets cut).
        if seen or len(self.samples) < MIN_SAMPLES or (self.wide and self.new_samples == 0):
            return None
        row = statistics.median(r for _, r in self.samples)
        top = max(self.search["top"], min(t for t, _ in self.samples) - ROOM_ROWS * row)
        # Up when the subtitles reach higher than the band (a band saved last time); down only when worth it.
        if not (top < self.region["top"] - 1e-4 or top - self.region["top"] >= MIN_GAIN):
            return None
        self.region = {**SEARCH, "top": round(top, 4), "height": round(_bottom(SEARCH) - top, 4)}
        return dict(self.region)


# ---------------------------------------------------------------- learned bands, per game

def load(path: Path, game_key: str) -> dict | None:
    try:
        r = json.loads(path.read_text(encoding="utf-8")).get(game_key)
    except (OSError, ValueError, AttributeError):
        return None
    return r if _valid(r) else None


def save(path: Path, game_key: str, region: dict) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[game_key] = {k: round(float(region[k]), 4) for k in ("left", "top", "width", "height")}
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass
