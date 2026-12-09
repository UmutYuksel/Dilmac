"""The app updates itself from GitHub Releases (the release workflow, .github/workflows/release.yml, builds them).

Every release carries latest.json next to the files:
    {"version": "2026.11.29.12", "tag": "v2026.11.29.12", "notes": "...",
     "files": {"Dilmac.exe": {"sha256": "...", "size": 123}, "Dilmac-Setup-2026.11.29.12.exe": {...}}}
github.com/<repo>/releases/latest/download/latest.json always points at the newest one (no API, no rate limit).

check()     the manifest, and an Update if it is newer than this build (only in a built exe: from source the
            version is unknown and git is the way to update).
download()  the right file for how this copy was installed, checked against the manifest's SHA-256 and size.
apply()     a small PowerShell script waits for this app to exit, then
              installed (Dilmac-Setup, unins000.exe next to the exe): runs the new setup silently, which keeps the
                settings (%LOCALAPPDATA%\\Dilmac) and starts the app again (installer\\dilmac.iss, /relaunch=1);
              portable (Dilmac.exe with its pc\\ data folder, as on the developer's PC): puts the new exe in place of
                the old one (the old one is kept in the updates folder) and starts it.
The caller then closes the app.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import netutil
import paths

REPO = "UmutYuksel/Dilmac"
MANIFEST_URL = f"https://github.com/{REPO}/releases/latest/download/latest.json"
DOWNLOAD_URL = "https://github.com/{repo}/releases/download/{tag}/{name}"
UPDATES = paths.DATA / "updates"
CHECK_EVERY = 6 * 3600
MAX_MANIFEST = 256 * 1024
MAX_FILE = 1024 ** 3
_VERSION_RE = re.compile(r"\d{4}\.\d{1,2}\.\d{1,2}(\.\d{1,6})?")
_NAME_RE = re.compile(r"Dilmac(-Setup-[\d.]+)?\.exe")

try:  # written by build_exe.py for the build only
    from _build_config import VERSION as BUILD_VERSION  # type: ignore
except ImportError:
    BUILD_VERSION = ""


class UpdateError(Exception):
    pass


@dataclass
class Update:
    version: str
    tag: str
    notes: str
    name: str        # the file this copy needs
    sha256: str
    size: int

    @property
    def url(self) -> str:
        return DOWNLOAD_URL.format(repo=REPO, tag=self.tag, name=self.name)

    def as_dict(self) -> dict:
        return {"version": self.version, "notes": self.notes, "size_mb": round(self.size / 1e6, 1)}


def current_version() -> str:
    """This build's version ("2026.11.29.12"); empty when running from source."""
    return BUILD_VERSION if paths.FROZEN else ""


def parse(version: str) -> tuple[int, ...]:
    v = str(version or "").strip().lstrip("v")
    if not _VERSION_RE.fullmatch(v):
        return ()
    return tuple(int(x) for x in v.split("."))


def is_newer(new: str, old: str) -> bool:
    a, b = parse(new), parse(old)
    return bool(a) and bool(b) and a > b


def install_kind(exe: Path | None = None) -> str:
    """'installed' (Dilmac-Setup put it there), 'portable' (a bare exe) or '' (running from source)."""
    if exe is None:
        if not paths.FROZEN:
            return ""
        exe = Path(sys.executable)
    return "installed" if (exe.parent / "unins000.exe").is_file() else "portable"


def _get(url: str, timeout: float = 15):
    req = urllib.request.Request(url, headers={"User-Agent": f"Dilmac/{current_version() or 'dev'}"})
    return netutil.urlopen(req, timeout=timeout)


def from_manifest(data: dict, kind: str, current: str) -> Update | None:
    """The Update this copy should take from a manifest, or None (not newer, nothing for this kind, malformed)."""
    if not isinstance(data, dict):
        return None
    version = str(data.get("version") or "")
    if not is_newer(version, current):
        return None
    tag = str(data.get("tag") or f"v{version}")
    if tag != f"v{version}":
        return None
    files = data.get("files") if isinstance(data.get("files"), dict) else {}
    want = "Dilmac.exe" if kind == "portable" else f"Dilmac-Setup-{version}.exe"
    f = files.get(want)
    if not (isinstance(f, dict) and _NAME_RE.fullmatch(want)):
        return None
    sha, size = str(f.get("sha256") or "").lower(), f.get("size")
    if not (re.fullmatch(r"[0-9a-f]{64}", sha) and type(size) is int and 0 < size <= MAX_FILE):
        return None
    notes = str(data.get("notes") or "")[:4000]
    return Update(version, tag, notes, want, sha, size)


def check(timeout: float = 15) -> Update | None:
    """The newer release for this copy, or None. Raises UpdateError when GitHub cannot be reached."""
    kind, current = install_kind(), current_version()
    if not kind or not current:
        return None
    try:
        with _get(MANIFEST_URL, timeout) as r:
            raw = r.read(MAX_MANIFEST + 1)
    except Exception as e:
        raise UpdateError(f"güncelleme bilgisi alınamadı: {e}") from e
    if len(raw) > MAX_MANIFEST:
        raise UpdateError("güncelleme bilgisi çok büyük")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as e:
        raise UpdateError(f"güncelleme bilgisi okunamadı: {e}") from e
    return from_manifest(data, kind, current)


def download(update: Update, progress=None, folder: Path | None = None, opener=None) -> Path:
    """Downloads the update's file into the updates folder and checks it; progress(done_bytes, total_bytes)."""
    folder = folder or UPDATES
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / update.name
    if dest.is_file() and dest.stat().st_size == update.size and _sha256(dest) == update.sha256:
        return dest  # an earlier attempt got it already
    part = dest.with_suffix(".part")
    h = hashlib.sha256()
    done = 0
    try:
        with (opener or _get)(update.url, 60) as r, open(part, "wb") as out:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                done += len(chunk)
                if done > update.size:
                    raise UpdateError("dosya beklenenden büyük geldi")
                h.update(chunk)
                out.write(chunk)
                if progress:
                    progress(done, update.size)
    except UpdateError:
        part.unlink(missing_ok=True)
        raise
    except Exception as e:
        part.unlink(missing_ok=True)
        raise UpdateError(f"indirilemedi: {e}") from e
    if done != update.size or h.hexdigest() != update.sha256:
        part.unlink(missing_ok=True)
        raise UpdateError("indirilen dosya bozuk (SHA-256 tutmadı)")
    part.replace(dest)
    return dest


def cleanup(folder: Path | None = None) -> None:
    """At start: the downloads of an update that is now installed go (Dilmac-previous.exe, the portable copy's
    way back, stays)."""
    folder = folder or UPDATES
    if not folder.is_dir():
        return
    for f in folder.iterdir():
        if f.is_file() and (f.suffix == ".part" or _NAME_RE.fullmatch(f.name)):
            try:
                f.unlink()
            except OSError:
                pass


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# The script waits for the app (the onefile exe is two processes: the bootloader and Python), then installs.
SCRIPT = r"""param([string]$Kind, [string]$Package, [string]$Target, [string]$Old, [string]$Pids)
$ErrorActionPreference = 'Stop'
$log = Join-Path (Split-Path $Package) 'update.log'
function Say($t) { Add-Content -LiteralPath $log -Value ((Get-Date -Format 's') + ' ' + $t) -Encoding UTF8 }
# A path with its 8.3 short names (DILMAU~1) spelled out: Windows reports a process's path as it was started.
function LongPath($p) {
  try { $p = [IO.Path]::GetFullPath($p) } catch { return $p }
  $parts = $p.Split('\'); $acc = $parts[0] + '\'
  for ($i = 1; $i -lt $parts.Length; $i++) {
    if (-not $parts[$i]) { continue }
    $hit = @(); try { $hit = @([IO.Directory]::EnumerateFileSystemEntries($acc, $parts[$i])) } catch {}
    $acc = if ($hit.Count -eq 1) { $hit[0] } else { Join-Path $acc $parts[$i] }
  }
  $acc
}
try {
  foreach ($id in ($Pids -split ',')) { Wait-Process -Id $id -Timeout 60 -ErrorAction SilentlyContinue }
  # Any other copy still running from this exe (one opened during the update, a bootloader left behind) keeps the
  # file locked: the setup then gives up (exit code 5) and the update never lands. Give it a moment, then stop it.
  $full = LongPath $Target
  $leaf = Split-Path $Target -Leaf
  for ($i = 0; $i -lt 30; $i++) {
    $left = @(Get-CimInstance Win32_Process -Filter "Name='$leaf'" -ErrorAction SilentlyContinue |
      Where-Object { $_.ExecutablePath -and ((LongPath $_.ExecutablePath) -ieq $full) })
    if (-not $left) { break }
    if ($i -eq 10) {
      foreach ($p in $left) { Say "hala açık, kapatılıyor: $($p.ProcessId)"; Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
    }
    Start-Sleep -Milliseconds 500
  }
  Start-Sleep -Milliseconds 800
  if ($Kind -eq 'installed') {
    Say "kurulum: $Package"
    $setupLog = Join-Path (Split-Path $Package) 'setup.log'
    $p = Start-Process -FilePath $Package -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/CLOSEAPPLICATIONS','/relaunch=1',"/LOG=`"$setupLog`"" -PassThru -Wait
    Say "kurulum bitti ($($p.ExitCode))"
    if ($p.ExitCode -ne 0 -and (Test-Path -LiteralPath $Target)) {
      Say "kurulum olmadı (ayrıntı: setup.log); eski sürüm yeniden açılıyor"
      Start-Process -FilePath "$env:WINDIR\explorer.exe" -ArgumentList "`"$Target`""
    }
  } else {
    for ($i = 0; $i -lt 30; $i++) {
      try {
        if (Test-Path -LiteralPath $Target) { Move-Item -LiteralPath $Target -Destination $Old -Force }
        Move-Item -LiteralPath $Package -Destination $Target -Force
        break
      } catch { Start-Sleep -Seconds 1 }
    }
    if (-not (Test-Path -LiteralPath $Target)) { Move-Item -LiteralPath $Old -Destination $Target -Force; throw 'exe değiştirilemedi' }
    Say "yeni exe yerinde: $Target"
    Start-Process -FilePath $Target -WorkingDirectory (Split-Path $Target)
  }
} catch { Say "HATA: $_" }
"""


def clean_env(env: dict | None = None) -> dict:
    """This process's environment without the onefile bootloader's variables. Inherited down the chain (script →
    setup → new app), they make the new exe think it is already unpacked and load python3xx.dll from this app's
    _MEI folder, which is gone by then ("Failed to load Python DLL")."""
    env = dict(os.environ if env is None else env)
    for k in list(env):
        if k.upper().startswith("_PYI_") or k.upper() in ("_MEIPASS2", "_MEIPASS"):
            del env[k]
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # PyInstaller 6.9+: a new instance starts from scratch
    return env


def apply(update: Update, file: Path, exe: Path | None = None, popen=subprocess.Popen) -> None:
    """Starts the script that installs the update once this app has exited; the caller closes the app next."""
    exe = exe or Path(sys.executable)
    kind = install_kind(exe)
    script = file.parent / "apply-update.ps1"
    script.write_text(SCRIPT, encoding="utf-8-sig")  # with BOM: Windows PowerShell 5.1 reads it as UTF-8
    pids = sorted({os.getpid(), os.getppid()})
    args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
            "-File", str(script), "-Kind", kind, "-Package", str(file), "-Target", str(exe),
            "-Old", str(file.parent / "Dilmac-previous.exe"), "-Pids", ",".join(map(str, pids))]
    flags = 0x00000200 | 0x08000000  # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW (it outlives this app)
    popen(args, creationflags=flags, close_fds=True, cwd=str(file.parent), env=clean_env())
