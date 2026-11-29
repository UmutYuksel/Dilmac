"""checks.update_tv_app: the Android TV app is brought up to this build's version over adb when translation starts."""
import re
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import checks

ROOT = Path(__file__).resolve().parents[2]


class FakeAdb:
    """Answers adb commands; records them."""

    def __init__(self, state="device", version=7, install_code=0):
        self.state, self.version, self.install_code = state, version, install_code
        self.calls = []

    def __call__(self, args, **kw):
        a = args[1:]
        self.calls.append(a)
        out, code = "", 0
        if a[-1:] == ["get-state"]:
            out = self.state
        elif "dumpsys" in a:
            out = f"Packages:\n  Package [com.dilmac.tv]\n    versionCode={self.version} minSdk=26\n" if self.version else ""
        elif "install" in a:
            code, out = self.install_code, "Success" if self.install_code == 0 else "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]"
        return subprocess.CompletedProcess(args, code, out, "")

    def did(self, word):
        return any(word in c for c in self.calls)


class UpdateTvApp(unittest.TestCase):
    def run_with(self, adb):
        lines = []
        with mock.patch.object(checks, "adb_path", return_value=Path("adb.exe")), \
                mock.patch.object(checks.paths, "apk", return_value=Path("dilmac-tv.apk")):
            r = checks.update_tv_app("192.168.1.65", lines.append, run=adb)
        return r, lines

    def test_version_matches_the_manifest(self):
        manifest = (ROOT / "tv" / "AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertEqual(int(re.search(r'versionCode="(\d+)"', manifest).group(1)), checks.TV_APP_VERSION)

    def test_old_app_is_replaced_and_its_service_restarted(self):
        adb = FakeAdb(version=checks.TV_APP_VERSION - 1)
        r, lines = self.run_with(adb)
        self.assertTrue(r)
        self.assertTrue(adb.did("install"))
        self.assertTrue(adb.did("start-foreground-service"))
        self.assertFalse(adb.did("am") and any(c[-1:] == ["start"] for c in adb.calls))  # never its screen over the game
        self.assertIn("güncellendi", lines[-1])

    def test_current_app_is_left_alone(self):
        adb = FakeAdb(version=checks.TV_APP_VERSION)
        self.assertEqual(self.run_with(adb), (None, []))
        self.assertFalse(adb.did("install"))

    def test_no_permission_or_no_app_is_quiet(self):
        for adb in (FakeAdb(state="unauthorized"), FakeAdb(version=None)):
            self.assertEqual(self.run_with(adb), (None, []))
            self.assertFalse(adb.did("install"))

    def test_failed_install_says_so(self):
        r, lines = self.run_with(FakeAdb(version=1, install_code=1))
        self.assertFalse(r)
        self.assertIn("güncellenemedi", lines[-1])

    def test_without_adb_nothing_runs(self):
        with mock.patch.object(checks, "adb_path", return_value=None):
            self.assertIsNone(checks.update_tv_app("192.168.1.65", print, run=lambda *a, **k: self.fail("ran adb")))


if __name__ == "__main__":
    unittest.main()
