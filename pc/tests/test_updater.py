"""updater.py: version order, the manifest, the download check and the install script (run for real on a dummy exe)."""
import ctypes
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import updater as U


def manifest(version="2026.11.30.14", exe=b"new exe", setup=b"new setup"):
    return {"version": version, "tag": f"v{version}", "notes": "- yeni",
            "files": {"Dilmac.exe": {"sha256": hashlib.sha256(exe).hexdigest(), "size": len(exe)},
                      f"Dilmac-Setup-{version}.exe": {"sha256": hashlib.sha256(setup).hexdigest(), "size": len(setup)}}}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class Versions(unittest.TestCase):
    def test_order(self):
        self.assertTrue(U.is_newer("2026.11.29.12", "2026.11.27"))
        self.assertTrue(U.is_newer("v2026.12.1.3", "2026.11.30.99"))
        self.assertTrue(U.is_newer("2026.11.29.13", "2026.11.29.12"))
        self.assertFalse(U.is_newer("2026.11.29.12", "2026.11.29.12"))
        self.assertFalse(U.is_newer("2026.11.28.50", "2026.11.29.1"))

    def test_garbage_is_never_newer(self):
        for bad in ("", "latest", "2026.11", "1.0", "2026.11.29.1; rm", None):
            self.assertFalse(U.is_newer(bad, "2026.11.27"), bad)
            self.assertFalse(U.is_newer("2026.11.30", bad), bad)


class Manifest(unittest.TestCase):
    def test_portable_takes_the_exe_installed_the_setup(self):
        m = manifest()
        p = U.from_manifest(m, "portable", "2026.11.27")
        self.assertEqual((p.name, p.size), ("Dilmac.exe", 7))
        self.assertIn("/releases/download/v2026.11.30.14/Dilmac.exe", p.url)
        self.assertTrue(p.url.startswith("https://github.com/"))
        i = U.from_manifest(m, "installed", "2026.11.27")
        self.assertEqual(i.name, "Dilmac-Setup-2026.11.30.14.exe")
        self.assertEqual(i.as_dict()["version"], "2026.11.30.14")

    def test_not_newer(self):
        self.assertIsNone(U.from_manifest(manifest(), "portable", "2026.11.30.14"))
        self.assertIsNone(U.from_manifest(manifest(), "portable", "2026.12.1"))

    def test_malformed(self):
        m = manifest()
        m["tag"] = "v9999.1.1"  # the tag must be the version's: the file URL is built from it
        self.assertIsNone(U.from_manifest(m, "portable", "2026.11.27"))
        m = manifest()
        m["files"]["Dilmac.exe"]["sha256"] = "abc"
        self.assertIsNone(U.from_manifest(m, "portable", "2026.11.27"))
        m = manifest()
        m["files"]["Dilmac.exe"]["size"] = "7"
        self.assertIsNone(U.from_manifest(m, "portable", "2026.11.27"))
        m = manifest()
        del m["files"]["Dilmac-Setup-2026.11.30.14.exe"]
        self.assertIsNone(U.from_manifest(m, "installed", "2026.11.27"))
        self.assertIsNone(U.from_manifest(["x"], "portable", "2026.11.27"))

    def test_check_only_in_a_built_exe(self):
        with mock.patch.object(U.paths, "FROZEN", False), mock.patch.object(U, "_get") as get:
            self.assertIsNone(U.check())
            get.assert_not_called()

    def test_check_reads_the_manifest(self):
        import json

        with mock.patch.object(U.paths, "FROZEN", True), mock.patch.object(U, "BUILD_VERSION", "2026.11.27"), \
                mock.patch.object(U, "install_kind", return_value="installed"), \
                mock.patch.object(U, "_get", return_value=FakeResponse(json.dumps(manifest()).encode())) as get:
            u = U.check()
        self.assertEqual(get.call_args[0][0], U.MANIFEST_URL)
        self.assertEqual(u.name, "Dilmac-Setup-2026.11.30.14.exe")

    def test_check_unreachable(self):
        with mock.patch.object(U.paths, "FROZEN", True), mock.patch.object(U, "BUILD_VERSION", "2026.11.27"), \
                mock.patch.object(U, "install_kind", return_value="portable"), \
                mock.patch.object(U, "_get", side_effect=OSError("offline")):
            with self.assertRaises(U.UpdateError):
                U.check()


class Download(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_good_file(self):
        u = U.from_manifest(manifest(), "portable", "2026.11.27")
        seen = []
        path = U.download(u, lambda d, t: seen.append((d, t)), folder=self.dir,
                          opener=lambda url, timeout: FakeResponse(b"new exe"))
        self.assertEqual(path.read_bytes(), b"new exe")
        self.assertEqual(seen[-1], (7, 7))
        # Already there: not downloaded again.
        again = U.download(u, folder=self.dir, opener=lambda *a: self.fail("downloaded twice"))
        self.assertEqual(again, path)

    def test_bad_file_is_thrown_away(self):
        u = U.from_manifest(manifest(), "portable", "2026.11.27")
        for body in (b"evil ex", b"new exe and more"):
            with self.assertRaises(U.UpdateError):
                U.download(u, folder=self.dir, opener=lambda url, timeout, b=body: FakeResponse(b))
            self.assertEqual(list(self.dir.iterdir()), [])


class Cleanup(unittest.TestCase):
    def test_downloads_go_the_way_back_stays(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for name in ("Dilmac.exe", "Dilmac-Setup-2026.11.30.14.exe", "Dilmac.part", "Dilmac-previous.exe",
                         "update.log", "apply-update.ps1"):
                (folder / name).write_bytes(b"x")
            U.cleanup(folder)
            self.assertEqual(sorted(f.name for f in folder.iterdir()),
                             ["Dilmac-previous.exe", "apply-update.ps1", "update.log"])


class CleanEnv(unittest.TestCase):
    def test_onefile_variables_do_not_reach_the_new_app(self):
        env = U.clean_env({"PATH": "C:\\x", "_PYI_APPLICATION_HOME_DIR": "C:\\Temp\\_MEI1", "_PYI_ARCHIVE_FILE": "a",
                           "_PYI_PARENT_PROCESS_LEVEL": "1", "_MEIPASS2": "C:\\Temp\\_MEI1"})
        self.assertEqual(env, {"PATH": "C:\\x", "PYINSTALLER_RESET_ENVIRONMENT": "1"})

    def test_apply_passes_the_clean_environment(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []
            with mock.patch.dict(U.os.environ, {"_PYI_APPLICATION_HOME_DIR": "C:\\Temp\\_MEI1"}):
                U.apply(U.Update("2026.11.30.14", "v2026.11.30.14", "", "Dilmac.exe", "0" * 64, 1),
                        Path(d) / "Dilmac.exe", exe=Path(d) / "app" / "Dilmac.exe",
                        popen=lambda *a, **k: calls.append(k))
            env = calls[0]["env"]
            self.assertNotIn("_PYI_APPLICATION_HOME_DIR", env)
            self.assertEqual(env["PYINSTALLER_RESET_ENVIRONMENT"], "1")


class InstallKind(unittest.TestCase):
    def test_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "Dilmac.exe"
            self.assertEqual(U.install_kind(exe), "portable")
            (Path(d) / "unins000.exe").write_bytes(b"")
            self.assertEqual(U.install_kind(exe), "installed")


class GuiFlow(unittest.TestCase):
    """gui_web.Api: the page's Güncelle button downloads, starts the script and closes the app."""

    def setUp(self):  # its log lines must not end up in the user's pc\log.txt
        import subtitler

        p = mock.patch.object(subtitler, "log", lambda msg: None)
        p.start()
        self.addCleanup(p.stop)

    def test_install_update(self):
        import gui_web

        events = []

        class Bridge:
            window = None

            def emit(self, event, **d):
                events.append({"event": event, **d})

        api = gui_web.Api(Bridge(), start_checker=False)
        self.assertFalse(api.install_update()["ok"])  # nothing found yet
        u = U.from_manifest(manifest(), "portable", "2026.11.27")
        api._update = u

        def fake_download(update, progress):
            progress(3, 7)
            progress(7, 7)
            return Path("x")

        with mock.patch.object(gui_web.updater, "download", side_effect=fake_download), \
                mock.patch.object(gui_web.updater, "apply") as apply, \
                mock.patch.object(api, "_quit") as quit_, mock.patch.object(gui_web.threading, "Timer") as timer:
            r = api.install_update()
        self.assertTrue(r["ok"])
        apply.assert_called_once_with(u, Path("x"))
        self.assertEqual([e["pct"] for e in events if e["event"] == "update_progress"], [42, 100])
        timer.assert_called_once()
        self.assertIs(timer.call_args[0][1], quit_)
        self.assertEqual(api.state()["update"]["version"], "2026.11.30.14")

    def test_failed_download_can_be_retried(self):
        import gui_web

        api = gui_web.Api(type("B", (), {"window": None, "emit": lambda *a, **k: None})(), start_checker=False)
        api._update = U.from_manifest(manifest(), "portable", "2026.11.27")
        with mock.patch.object(gui_web.updater, "download", side_effect=U.UpdateError("bozuk")):
            r = api.install_update()
        self.assertFalse(r["ok"])
        self.assertIn("bozuk", r["error"])
        self.assertFalse(api._update_busy)


@unittest.skipUnless(sys.platform == "win32", "PowerShell")
class ApplyScript(unittest.TestCase):
    """The real script on a portable copy: a dummy 'exe' (a .cmd that writes a file) is swapped and started."""

    def test_portable_swap(self):
        with tempfile.TemporaryDirectory(prefix="dilmaç ı ") as d:  # non-ASCII and spaces like the real folder
            root = Path(d)
            target = root / "app" / "Dilmac.cmd"
            target.parent.mkdir()
            target.write_bytes(b"@echo old> started.txt\r\n")
            updates = root / "updates"
            updates.mkdir()
            new = updates / "Dilmac.cmd"
            new.write_bytes(b"@echo new> started.txt\r\n")
            u = U.Update("2026.11.30.14", "v2026.11.30.14", "", "Dilmac.exe", "0" * 64, 1)
            # A process that is still "the app" for a moment: the script must wait for it.
            app = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"])
            with mock.patch.object(U.os, "getpid", return_value=app.pid), \
                    mock.patch.object(U.os, "getppid", return_value=app.pid):
                started = []
                U.apply(u, new, exe=target, popen=lambda *a, **k: started.append(subprocess.Popen(*a, **k)))
            started[0].wait(timeout=60)
            app.wait()
            for _ in range(50):
                if (target.parent / "started.txt").is_file():
                    break
                time.sleep(0.1)
            self.assertEqual(target.read_bytes(), b"@echo new> started.txt\r\n")
            self.assertEqual((updates / "Dilmac-previous.exe").read_bytes(), b"@echo old> started.txt\r\n")
            self.assertEqual((target.parent / "started.txt").read_text().strip(), "new")
            self.assertIn("yeni exe yerinde", (updates / "update.log").read_text(encoding="utf-8-sig"))

    def test_another_copy_of_the_exe_is_stopped(self):
        """A second copy left running from the exe (opened during the update, a stray bootloader) locked it and
        the setup gave up with exit code 5 on every try: the script stops it and the update lands. With 8.3 short
        names (CI's TEMP is under RUNNER~1) on either side: Windows reports a process's path as it was
        started, so the same file can show up under two names."""
        for stray_short, target_short in ((True, True), (True, False), (False, True)):
            with self.subTest(stray_short=stray_short, target_short=target_short):
                self._stray_copy(stray_short, target_short)

    def _stray_copy(self, stray_short, target_short):
        ping = Path(os.environ.get("WINDIR", "C:\\Windows")) / "System32" / "PING.EXE"
        with tempfile.TemporaryDirectory(prefix="dilmaç ı ") as d:
            buf = ctypes.create_unicode_buffer(1024)
            short = Path(buf.value if ctypes.windll.kernel32.GetShortPathNameW(d, buf, 1024) else d)
            root = Path(d)
            (root / "app").mkdir()
            shutil.copy(ping, root / "app" / "Dilmac.exe")
            target = (short if target_short else root) / "app" / "Dilmac.exe"
            stray_exe = (short if stray_short else root) / "app" / "Dilmac.exe"
            stray = subprocess.Popen([str(stray_exe), "-n", "300", "127.0.0.1"], stdout=subprocess.DEVNULL,
                                     creationflags=0x08000000)
            try:
                updates = root / "updates"
                updates.mkdir()
                new = updates / "Dilmac.exe"
                new.write_bytes(b"new")
                u = U.Update("2026.11.30.14", "v2026.11.30.14", "", "Dilmac.exe", "0" * 64, 1)
                me = subprocess.Popen([sys.executable, "-c", "pass"])
                me.wait()
                with mock.patch.object(U.os, "getpid", return_value=me.pid),                         mock.patch.object(U.os, "getppid", return_value=me.pid):
                    started = []
                    U.apply(u, new, exe=target, popen=lambda *a, **k: started.append(subprocess.Popen(*a, **k)))
                started[0].wait(timeout=90)
                self.assertIsNotNone(stray.poll())
                self.assertEqual((root / "app" / "Dilmac.exe").read_bytes(), b"new")
                self.assertIn("kapatılıyor", (updates / "update.log").read_text(encoding="utf-8-sig"))
            finally:
                if stray.poll() is None:
                    stray.kill()
                stray.wait()

if __name__ == "__main__":
    unittest.main()
