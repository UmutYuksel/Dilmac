"""The player's own corrections of a translation ("Düzelt" next to a line on the main screen).

A correction:
  - is kept in DATA/corrections/<game>.json, a pack file that paths.pack_dirs() reads before every other pack, so it
    wins on this PC from then on;
  - reaches the running translator at once (subtitler.RunControl.correct);
  - with "Ortak havuza katkı" on, goes to the pack server as a suggestion (POST /v1/fixes): the English line, the
    translation shown and the player's one. Nothing reaches the game's pack for everyone by itself: we read the
    suggestions and take the good ones (pack_tool fixes). What could not be sent waits in DATA/fix-queue.json and is
    sent at the next start.

Lines are keyed without a speaker name ("Lucia: We go." -> "We go."), the way the translator looks them up, and the
translations without the label the app put in front of them ("Lucia: Gidiyoruz." -> "Gidiyoruz.").
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

import paths
import textutil as M

MAX_TR = 500
QUEUE_FILE = paths.DATA / "fix-queue.json"
QUEUE_MAX = 500
_LABEL = re.compile(r"^[^:\n]{1,40}:\s+")
_lock = threading.Lock()


def _one_line(text: str) -> str:
    return " ".join(str(text or "").split())


def clean(en: str, shown: str, tr: str, known=()) -> dict | None:
    """{key, en, shown, tr} for the server and the correction file, or None when there is nothing to correct (a table,
    a line too short, the same translation)."""
    if "\n" in str(en or "").strip():
        return None  # a table on screen: translated label by label, not one line
    name, body = M.split_speaker(M.normalize_text(_one_line(en)), known)
    shown, tr = _one_line(shown)[:MAX_TR], _one_line(tr)[:MAX_TR]
    if name:  # the app showed "<name>: <translation>"; the pack holds the translation alone
        shown, tr = _LABEL.sub("", shown, count=1), _LABEL.sub("", tr, count=1)
    key = M.text_key(body)
    if len(key) < 3 or not tr or tr == shown:
        return None
    return {"key": key, "en": body, "shown": shown, "tr": tr}


def file_for(game_title: str, folder: Path | None = None) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", M.normalize_text(game_title).casefold()
                  .translate(str.maketrans("çğıöşü", "cgiosu"))).strip("-") or "oyun"
    return (folder or paths.CORRECTIONS) / f"duzeltmeler-{slug[:50]}.json"


def save_local(game_title: str, fix: dict, folder: Path | None = None) -> Path:
    """Into this PC's correction pack for the game (made if missing); a newer correction of a line replaces the older."""
    dest = file_for(game_title, folder)
    with _lock:
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = {"game": game_title, "source": "Bu bilgisayarda yapılan düzeltmeler (Düzelt düğmesi).", "lines": {}}
        try:
            old = json.loads(dest.read_text(encoding="utf-8"))
            if isinstance(old, dict) and isinstance(old.get("lines"), dict):
                data["lines"] = old["lines"]
        except (OSError, ValueError):
            pass
        for en in [x for x in data["lines"] if M.text_key(x) == fix["key"]]:
            del data["lines"][en]
        data["lines"][fix["en"]] = fix["tr"]
        data["updated"] = time.strftime("%Y-%m-%d %H:%M")
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(dest)
    return dest


def _load(queue_file: Path) -> list[dict]:
    try:
        q = json.loads(queue_file.read_text(encoding="utf-8"))
        return [x for x in q if isinstance(x, dict)] if isinstance(q, list) else []
    except (OSError, ValueError):
        return []


def _save(queue_file: Path, q: list[dict]) -> None:
    try:
        queue_file.write_text(json.dumps(q[-QUEUE_MAX:], ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def enqueue(game_title: str, fix: dict, queue_file: Path | None = None) -> None:
    """For the server; the same line of the same game only once (the newest)."""
    queue_file = queue_file or QUEUE_FILE
    with _lock:
        q = [x for x in _load(queue_file) if not (x.get("game") == game_title and x.get("key") == fix["key"])]
        q.append({"game": game_title, **fix})
        _save(queue_file, q)


def flush(cfg: dict, log=print, queue_file: Path | None = None) -> int:
    """Sends the queued suggestions; what the server did not take stays queued. Returns how many were sent."""
    import pack_server

    queue_file = queue_file or QUEUE_FILE
    if pack_server.settings(cfg) is None or not cfg.get("share_lines", True):
        return 0
    with _lock:
        q = _load(queue_file)
    if not q:
        return 0
    by_game: dict[str, list[dict]] = {}
    for x in q:
        by_game.setdefault(str(x.get("game") or ""), []).append(x)
    sent: list[dict] = []
    for game, items in by_game.items():
        if not game:
            continue
        for i in range(0, len(items), 20):  # the server's MAX_FIXES
            part = items[i:i + 20]
            try:
                pack_server.post_fixes(cfg, game, [{k: x[k] for k in ("key", "en", "shown", "tr")} for x in part])
            except (pack_server.ServerError, KeyError, ValueError) as e:
                log(f"Düzeltme önerisi gönderilemedi ({e}); sonra yeniden denenecek.")
                break
            sent += part
    if sent:
        with _lock:
            done = {(x["game"], x["key"], x["tr"]) for x in sent}
            _save(queue_file, [x for x in _load(queue_file) if (x.get("game"), x.get("key"), x.get("tr")) not in done])
    return len(sent)
