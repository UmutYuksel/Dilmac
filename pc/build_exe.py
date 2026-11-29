"""Packs the GUI as a single-file Windows app: "Dilmac.exe" in the top folder.

Usage:  py pc\\build_exe.py [--setup] [--manifest] [--strict]
        py pc\\build_exe.py --set-ci-secrets   (once: the release workflow's secrets into GitHub, with gh)
Needs:  py -m pip install pyinstaller sv-ttk  (and requirements.txt); --setup also Inno Setup 6
        (winget install JRSoftware.InnoSetup --scope user) and makes Dilmac-Setup.exe from installer\\dilmac.iss.

The pack server's app secret is not in git: it is taken from DILMAC_APP_SECRET (the release workflow's secret) or
this PC's config.json (pack_secret, DPAPI) into a temporary pc\\_build_config.py for the build and deleted right after,
so the exe can reach the server. The same file carries VERSION (DILMAC_VERSION or today's date) for the updater.

--manifest  latest.json for the app's updater (pc/updater.py): version, release notes (DILMAC_NOTES_FILE) and the
            SHA-256 and size of Dilmac.exe and the setup.
--strict    stop instead of warning when a part is missing (secret, chiaki bridge, adb, TV app, voice model):
            the release workflow must not publish half an app.
DILMAC_PACKS_FROM_SERVER=1  the bundled packs come from the pack server (already hashed) instead of pc\\packs, which
            only our own PCs have.

The build folder is on an ASCII path (%LOCALAPPDATA%\\dilmac-exe): OneDrive syncing and the 'ı' in the path
must not get in the way. The exe uses the pc\\ folder next to it as its data folder (config.json, cache, frames,
glossary).
"""
from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PC = Path(__file__).resolve().parent
PROJECT = PC.parent
WORK_DIR = Path(os.environ.get("LOCALAPPDATA", PC)) / "dilmac-exe"
APP_NAME = "Dilmac"


def make_icon(dest: Path) -> None:
    """App icon: dark blue background, two subtitle lines and 'TR'."""
    dims = 256
    im = Image.new("RGBA", (dims, dims), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 8, dims - 8, dims - 8], radius=52, fill=(0, 55, 145))
    d.rounded_rectangle([44, 150, 212, 172], radius=11, fill=(255, 255, 255))
    d.rounded_rectangle([72, 190, 184, 210], radius=10, fill=(170, 200, 255))
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 92)
    except OSError:
        font = ImageFont.load_default()
    d.text((dims / 2, 82), "TR", font=font, fill=(255, 255, 255), anchor="mm")
    im.save(dest, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def find_platform_tools() -> Path | None:
    """Android SDK platform-tools with adb.exe and its two DLLs."""
    roots = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
             str(Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk")]
    for root in roots:
        if root:
            d = Path(root) / "platform-tools"
            if all((d / n).is_file() for n in ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll")):
                return d
    return None


BUILD_CONFIG = PC / "_build_config.py"
VERSION = os.environ.get("DILMAC_VERSION") or time.strftime("%Y.%m.%d")  # a second build on a day: set DILMAC_VERSION


def write_build_config() -> bool:
    """The app secret for the exe (from this PC's encrypted config); never printed, deleted after the build."""
    sys.path.insert(0, str(PC))
    import subtitler as A

    secret = os.environ.get("DILMAC_APP_SECRET") or str(A.load_config().get("pack_secret") or "")
    if not secret:
        warn("config.json'da pack_secret yok; exe paket sunucusuna bağlanamaz.")
        return False
    BUILD_CONFIG.write_text(f"APP_SECRET = {secret!r}\nVERSION = {VERSION!r}\n", encoding="utf-8")
    return True


STRICT = "--strict" in sys.argv


def warn(text: str) -> None:
    if STRICT:
        raise SystemExit(f"HATA (--strict): {text}")
    print("UYARI: " + text)


def server_packs(out: Path) -> Path | None:
    """The packs as the apps get them from the pack server (hashed, signatures checked by sync_packs)."""
    sys.path.insert(0, str(PC))
    import pack_server

    secret = os.environ.get("DILMAC_APP_SECRET") or ""
    got = pack_server.sync_packs({"pack_secret": secret}, print, folder=out, force=True)
    (out / pack_server.STATE_FILE).unlink(missing_ok=True)
    print(f"Sunucudan paketler: {got}")
    if not any(out.glob("*.json")):
        warn("paket sunucusundan paket gelmedi; exe paketsiz çıkar (ilk açılışta indirir).")
        return None
    return out


def hashed_packs() -> Path | None:
    """The packs go into the exe only as hashed copies (pack.to_hashed): no game's English text in what we hand out.
    The app finds the lines by hash; fresh ones come from the pack server anyway."""
    import json

    if os.environ.get("DILMAC_PACKS_FROM_SERVER"):
        out = WORK_DIR / "packs-hashed"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        return server_packs(out)
    sys.path.insert(0, str(PC))
    from pack import to_hashed

    src = PC / "packs"
    files = sorted(src.glob("*.json")) if src.is_dir() else []
    if not files:
        return None
    out = WORK_DIR / "packs-hashed"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        (out / f.name).write_text(json.dumps(to_hashed(data), ensure_ascii=False), encoding="utf-8")
    return out


def find_iscc() -> Path | None:
    for root in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("ProgramFiles", "")):
        p = Path(root) / ("Programs" if root == os.environ.get("LOCALAPPDATA") else "") / "Inno Setup 6" / "ISCC.exe"
        if root and p.is_file():
            return p
    return None


def build_setup() -> Path:
    iscc = find_iscc()
    if iscc is None:
        raise SystemExit("Inno Setup 6 yok: winget install JRSoftware.InnoSetup --scope user")
    import subprocess

    script = PROJECT / "installer" / "dilmac.iss"
    model = PC / "voices" / "model" / "nemo_en_titanet_small.onnx"
    args = [str(iscc), f"/DAppVersion={VERSION}", f"/DProject={PROJECT}"]
    if model.is_file():
        args.append(f"/DVoiceModel={model}")
    else:
        warn("ses modeli yok; kurulumda konuşanı sesinden tanıma kapalı olur.")
    subprocess.run(args + [str(script)], check=True)
    out = PROJECT / f"Dilmac-Setup-{VERSION}.exe"
    print(f"\nKurulum hazır: {out}  ({out.stat().st_size / 1e6:.1f} MB)")
    return out


def write_manifest(setup: Path | None) -> Path:
    """latest.json next to the release's files (pc/updater.py reads it)."""
    import hashlib
    import json

    def entry(p: Path) -> dict:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return {"sha256": h.hexdigest(), "size": p.stat().st_size}

    notes_file = os.environ.get("DILMAC_NOTES_FILE")
    notes = Path(notes_file).read_text(encoding="utf-8") if notes_file and Path(notes_file).is_file() else ""
    files = {f"{APP_NAME}.exe": entry(PROJECT / f"{APP_NAME}.exe")}
    if setup is not None:
        files[setup.name] = entry(setup)
    out = PROJECT / "latest.json"
    out.write_text(json.dumps({"version": VERSION, "tag": f"v{VERSION}", "notes": notes.strip()[:4000],
                               "files": files}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Güncelleme bilgisi: {out}")
    return out


def tv_keystore() -> Path | None:
    """The TV app's signing key (tv/build.ps1). Built from Claude's shell it may sit in the MSIX package's
    virtual LocalAppData, which a normal shell sees under Packages\\Claude_*."""
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    candidates = [local / "dilmac-debug.keystore"]
    candidates += sorted((local / "Packages").glob("Claude_*/LocalCache/Local/dilmac-debug.keystore"))
    return next((p for p in candidates if p.is_file()), None)


def set_ci_secrets() -> None:
    """The two secrets the release workflow (.github/workflows/release.yml) needs, into the GitHub repo with the gh
    CLI. The values go through stdin and are never printed."""
    import base64
    import subprocess

    sys.path.insert(0, str(PC))
    import subtitler as A
    import updater

    secret = str(A.load_config().get("pack_secret") or "")
    if not secret:
        raise SystemExit("config.json'da pack_secret yok.")
    ks = tv_keystore()
    if ks is None:
        raise SystemExit("dilmac-debug.keystore bulunamadı (TV uygulamasının imza anahtarı).")
    for name, value in (("DILMAC_APP_SECRET", secret),
                        ("DILMAC_TV_KEYSTORE", base64.b64encode(ks.read_bytes()).decode("ascii"))):
        subprocess.run(["gh", "secret", "set", name, "--repo", updater.REPO], input=value.encode("ascii"), check=True)
        print(f"{name} GitHub'a yüklendi.")


def main() -> None:
    if "--set-ci-secrets" in sys.argv:
        return set_ci_secrets()
    try:
        build(write_build_config())
    finally:
        BUILD_CONFIG.unlink(missing_ok=True)
    setup = build_setup() if "--setup" in sys.argv else None
    if "--manifest" in sys.argv:
        write_manifest(setup)


def build(with_secret: bool) -> None:
    import PyInstaller.__main__

    icon = PC / "icon.ico"
    make_icon(icon)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    sep = os.pathsep
    data_ = [(PC / "glossary", "glossary"), (icon, ".")]
    hashed = hashed_packs()
    if hashed is not None:
        data_.append((hashed, "packs"))
    apk = PROJECT / "dilmac-tv.apk"
    if apk.is_file():
        data_.append((apk, "."))
    else:
        warn("dilmac-tv.apk yok (tv\\build.ps1); Android TV'ye kurma düğmesi exe'de çalışmaz.")
    # The LG (and later Samsung) TV web app: lg_tv.build_ipk packs it on the user's PC.
    data_.append((PROJECT / "tv-web", "tv-web"))
    # Samsung's public intermediate certificates: the signature's certificate chain (samsung_tv.chain).
    data_.append((PC / "samsung_ca", "samsung_ca"))
    # The HTML GUI (gui_web.py) and pywebview with its Edge WebView2 loader (pythonnet).
    data_.append((PC / "ui", "ui"))
    args = [
        str(PC / "gui.py"),
        "--name", APP_NAME,
        "--onefile", "--windowed", "--noconfirm", "--clean",
        "--icon", str(icon),
        "--paths", str(PC),
        "--workpath", str(WORK_DIR / "build"),
        "--specpath", str(WORK_DIR),
        "--distpath", str(WORK_DIR / "dist"),
        "--collect-data", "spellchecker",
        "--collect-data", "sv_ttk",
        "--collect-all", "winrt",
        # Direct PS5 connection (ps5_direct.py): PyAV's FFmpeg decodes the video.
        "--collect-all", "av",
        # Speaker recognition by voice (audio.py): sherpa-onnx + onnxruntime DLLs. The model is not in the exe, it is
        # in pc\voices\model.
        "--collect-all", "sherpa_onnx",
        "--collect-all", "webview",
        # OPUS-MT translation (opus_mt.py); the model itself is downloaded into pc\models\ on first use.
        "--collect-all", "ctranslate2",
        "--collect-all", "sentencepiece",
        "--collect-all", "clr_loader",
        "--collect-all", "pythonnet",
        "--exclude-module", "pyremoteplay",
        "--exclude-module", "PySide6",
    ]
    if with_secret:
        args += ["--hidden-import", "_build_config"]
    for source, dest in data_:
        args += ["--add-data", f"{source}{sep}{dest}"]
    # chiaki-ng's connection library and the bridge (built with chiaki_bridge/build.sh) go into the "chiaki" folder
    # in the exe.
    bridge = PC / "chiaki_bridge" / "bin"
    if (bridge / "chiaki_bridge.dll").is_file():
        for dll in sorted(bridge.glob("*.dll")):
            args += ["--add-binary", f"{dll}{sep}chiaki"]
    else:
        warn("chiaki_bridge/bin/chiaki_bridge.dll yok; doğrudan PS5 bağlantısı exe'de çalışmaz.")
    # adb (Android platform-tools) goes into the "adb" folder: the TV row's install button must work on PCs without
    # the Android SDK (checks.adb_path looks there first).
    tools = find_platform_tools()
    if tools is not None:
        for name in ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll"):
            args += ["--add-binary", f"{tools / name}{sep}adb"]
    else:
        warn("adb (Android SDK platform-tools) bulunamadı; TV uygulamasını kurma düğmesi exe'de çalışmaz.")
    PyInstaller.__main__.run(args)
    output = WORK_DIR / "dist" / f"{APP_NAME}.exe"
    dest = PROJECT / f"{APP_NAME}.exe"
    shutil.copy2(output, dest)
    print(f"\nHazır: {dest}  ({dest.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
