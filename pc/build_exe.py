"""Packs the GUI as a single-file Windows app: "Dilmac.exe" in the top folder.

Usage:  py pc\\build_exe.py [--no-exe] [--setup] [--manifest] [--strict]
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
--no-exe    use the Dilmac.exe already in the top folder. The release workflow builds in three calls so it can sign
            between them: the exe, then (with the signed exe inside) the setup, then latest.json from the signed files.

Both the exe and the setup carry the product name "Dilmaç" and VERSION in their version info: code signing
(SignPath, .signpath/) checks these on every file it signs.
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

PC = Path(__file__).resolve().parent
PROJECT = PC.parent
WORK_DIR = Path(os.environ.get("LOCALAPPDATA", PC)) / "dilmac-exe"
APP_NAME = "Dilmac"


def make_icon(dest: Path) -> None:
    """App icon (logo.py)."""
    sys.path.insert(0, str(PC))
    import logo

    logo.save_ico(dest)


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
PRODUCT_NAME = "Dilmaç"  # the same in installer\dilmac.iss (AppName) and .signpath\artifact-configurations\*.xml


def version_numbers(version: str) -> tuple[int, int, int, int]:
    """Windows' fixed version: four numbers of at most 65535 ("2026.12.16.25"; a local build has three)."""
    nums = [min(int(n), 65535) for n in version.split(".") if n.isdigit()][:4]
    return tuple(nums + [0] * (4 - len(nums)))  # type: ignore[return-value]


def version_info_text(version: str = VERSION) -> str:
    """PyInstaller's --version-file: the exe's version info (Explorer's Details tab; checked by the code signing)."""
    nums = version_numbers(version)
    strings = [("CompanyName", PRODUCT_NAME), ("FileDescription", PRODUCT_NAME), ("FileVersion", version),
               ("InternalName", APP_NAME), ("LegalCopyright", "GNU AGPL-3.0"),
               ("OriginalFilename", f"{APP_NAME}.exe"), ("ProductName", PRODUCT_NAME), ("ProductVersion", version)]
    entries = ",\n        ".join(f"StringStruct({k!r}, {v!r})" for k, v in strings)
    # 0x041F = Turkish, 1200 = Unicode.
    return (f"VSVersionInfo(\n"
            f"  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,\n"
            f"                    fileType=0x1, subtype=0x0, date=(0, 0)),\n"
            f"  kids=[\n"
            f"    StringFileInfo([StringTable('041F04B0', [\n        {entries}])]),\n"
            f"    VarFileInfo([VarStruct('Translation', [0x041F, 1200])])\n"
            f"  ]\n"
            f")\n")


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
    if "--no-exe" not in sys.argv:
        try:
            build(write_build_config())
        finally:
            BUILD_CONFIG.unlink(missing_ok=True)
    elif not (PROJECT / f"{APP_NAME}.exe").is_file():
        raise SystemExit(f"--no-exe: {APP_NAME}.exe yok, önce exe'yi derle.")
    setup = build_setup() if "--setup" in sys.argv else None
    if "--manifest" in sys.argv:
        if setup is None:  # --no-exe --manifest after a signed setup: the setup this version made
            built = PROJECT / f"Dilmac-Setup-{VERSION}.exe"
            setup = built if built.is_file() else None
        write_manifest(setup)


def build(with_secret: bool) -> None:
    import PyInstaller.__main__

    icon = PC / "icon.ico"
    make_icon(icon)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    version_file = WORK_DIR / "version-info.txt"
    version_file.write_text(version_info_text(), encoding="utf-8")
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
        "--version-file", str(version_file),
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
