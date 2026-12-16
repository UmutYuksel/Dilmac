"""Problem report: one zip on the desktop with what it takes to find a problem from afar (an LG TV at a friend's
house, a crash on someone else's PC). Nothing is sent anywhere: the user passes the file on themselves.

In the zip:
  bilgi.txt     app version, Windows, the connection settings in short, the last connection checks, the packs,
                crash dumps (names only) and the user's own note
  config.json   the settings without their secrets (API keys, tokens, passphrases: only "set" / "not set")
  log.txt, log.old.txt, update.log, setup.log   with keys and tokens in URLs and headers masked

Not in it: ps5-pairing.json (PSN account and Remote Play keys), lg-tv.json, Samsung certificates, the translation
cache, recorded lines, frames, voice clips and crash dumps (a dump holds the app's memory, secrets included).
"""
from __future__ import annotations

import ctypes
import json
import os
import platform
import re
import sys
import time
import zipfile
from pathlib import Path

import paths

# Settings whose value is a secret: only whether they are set goes into the report.
SECRET_KEY = re.compile(r"secret|token|key|pass|cookie|regist|account", re.I)
# Masked in log lines: keys and tokens in URLs and headers, Google API keys.
_SCRUB = [
    (re.compile(r"(?i)([?&](?:key|api_key|token|access_token|refresh_token|code|sessiontoken|passphrase)=)"
                r"[^&\s\"'<>]+"), r"\1***"),
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"), r"\1 ***"),
    (re.compile(r"(?i)(x-[a-z-]*(?:secret|token|key|signature)[a-z-]*\s*[:=]\s*)\S+"), r"\1***"),
    (re.compile(r"AIza[0-9A-Za-z_-]{35}"), "***"),
]
LOG_LIMIT = 3_000_000  # bytes of each log, from its end
CRASH_DUMPS = Path(os.environ.get("LOCALAPPDATA", "")) / "CrashDumps"
ISSUES_URL = "https://github.com/UmutYuksel/Dilmac/issues/new"


def scrub(text: str) -> str:
    for pattern, repl in _SCRUB:
        text = pattern.sub(repl, text)
    return text


def safe_config(cfg: dict) -> dict:
    """The settings with every secret replaced by whether it is set."""
    def clean(d):
        out = {}
        for k, v in d.items():
            if SECRET_KEY.search(str(k)):
                out[k] = "(ayarlı)" if v else "(boş)"
            elif isinstance(v, dict):
                out[k] = clean(v)
            else:
                out[k] = v
        return out
    return clean(cfg)


def desktop() -> Path:
    """The user's desktop (also when OneDrive moved it), else the home folder."""
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

        # FOLDERID_Desktop {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
        fid = GUID(0xB4BFCC3A, 0xDB2C, 0x424C, (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
            p = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            if p.is_dir():
                return p
    except (AttributeError, OSError):
        pass
    p = Path.home() / "Desktop"
    return p if p.is_dir() else Path.home()


def _tail(path: Path, limit: int = LOG_LIMIT) -> str:
    with open(path, "rb") as f:
        size = f.seek(0, os.SEEK_END)
        f.seek(max(0, size - limit))
        data = f.read()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # a UTF-16 log (small: read whole)
        return data.decode("utf-16", errors="replace")
    text = data.decode("utf-8", errors="replace").lstrip("﻿")
    if size > limit:  # the first line is cut: drop it
        text = "[… baştan kısaltıldı]\n" + text.split("\n", 1)[-1]
    return text


def _when(t: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t))


def info_text(version: str, cfg: dict, statuses: dict, note: str = "") -> str:
    lines = [
        f"Dilmaç {version}" + (" (exe)" if paths.FROZEN else " (kaynak kod)"),
        f"Rapor: {_when(time.time())}",
        f"Windows: {platform.platform()}  {platform.machine()}",
        f"Python: {sys.version.split()[0]}",
        "",
        "Ayarlar (özet):",
    ]
    for k in ("game", "game_mode", "engine", "connection", "ps5_resolution", "tv_type", "tv_ip", "tv_hdmi",
              "tv_web_port", "region_mode", "voice_recognition", "share_lines"):
        if k in cfg:
            lines.append(f"  {k}: {cfg[k]}")
    lines.append(f"  PS5 eşlemesi: {'var' if paths.PAIRING_FILE.is_file() else 'yok'}")
    lines.append(f"  LG anahtarı: {'var' if paths.LG_FILE.is_file() else 'yok'}")
    lines += ["", "Son denetimler:"]
    for name, s in (statuses or {}).items():
        lines.append(f"  {name}: [{s.get('level', '?')}] {s.get('txt', '')}")
    if not statuses:
        lines.append("  (yok)")
    lines += ["", "Paketler:"]
    found = False
    for d in paths.pack_dirs():
        for f in sorted(d.glob("*.json")):
            found = True
            lines.append(f"  {f.parent.name}/{f.name}  {f.stat().st_size // 1024} KB  {_when(f.stat().st_mtime)}")
    if not found:
        lines.append("  (yok)")
    dumps = sorted(CRASH_DUMPS.glob("Dilmac.exe.*.dmp"), key=lambda p: p.stat().st_mtime, reverse=True) \
        if CRASH_DUMPS.is_dir() else []
    lines += ["", "Çökme dökümleri (yalnız adları; dosyalar rapora konmadı):"]
    lines += [f"  {p.name}  {p.stat().st_size // 1024} KB  {_when(p.stat().st_mtime)}" for p in dumps[:10]] or ["  (yok)"]
    if note.strip():
        lines += ["", "Kullanıcının notu:", note.strip()]
    return "\n".join(lines) + "\n"


def make_report(version: str, cfg: dict, statuses: dict | None = None, note: str = "",
                dest: Path | None = None) -> Path:
    """Writes the zip and returns its path."""
    dest = dest or desktop()
    out = dest / f"Dilmac-sorun-raporu-{time.strftime('%Y-%m-%d-%H%M%S')}.zip"
    updates = paths.DATA / "updates"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("bilgi.txt", info_text(version, cfg, statuses or {}, note))
        z.writestr("config.json", json.dumps(safe_config(cfg), ensure_ascii=False, indent=1))
        for path, name in ((paths.LOG_FILE, "log.txt"), (paths.LOG_FILE.with_name("log.old.txt"), "log.old.txt"),
                           (updates / "update.log", "update.log"), (updates / "setup.log", "setup.log")):
            if path.is_file():
                z.writestr(name, scrub(_tail(path)))
    return out
