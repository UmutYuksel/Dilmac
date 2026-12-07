"""Text size on the TV: a fixed size, independent of the row height OCR measures."""
import json
import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import subtitler as A  # noqa: E402
import checks as B  # noqa: E402


class FontSizeTest(unittest.TestCase):
    def test_default_matches_game_subtitle(self):
        self.assertEqual(A.font_px({}), A.BASE_FONT_PX)
        self.assertEqual(A.font_px({"font_px": None, "font_scale": 1.0}), A.BASE_FONT_PX)

    def test_old_scale_setting_becomes_px(self):
        self.assertEqual(A.font_px({"font_px": None, "font_scale": 1.5}), 48)

    def test_px_overrides_scale_and_clamps(self):
        self.assertEqual(A.font_px({"font_px": 40, "font_scale": 2.0}), 40)
        self.assertEqual(A.font_px({"font_px": 500}), 96)
        self.assertEqual(A.font_px({"font_px": 3}), 12)

    def test_line_height_screen_ratio(self):
        self.assertAlmostEqual(A.line_height({"font_px": 54}), 0.05)
        self.assertAlmostEqual(A.line_height({"font_px": 54}, "objective"), round(54 * A.OBJECTIVE_RATIO / 1080, 4))


class SampleTextTest(unittest.TestCase):
    def test_send_tv_text_fixed_px(self):
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        received = []

        def accepted():
            c, _ = server.accept()
            with c:
                received.append(c.makefile(encoding="utf-8").readline())

        t = threading.Thread(target=accepted, daemon=True)
        t.start()
        with mock.patch.object(B, "TV_PORT", server.getsockname()[1]):
            self.assertTrue(B.send_tv_text("127.0.0.1", "deneme", {"font_px": 54, "font_scale": 3.0}))
        t.join(2)
        server.close()
        m = json.loads(received[0])
        self.assertAlmostEqual(m["lineh"], 0.05)
        self.assertEqual(m["scale"], 1.0)


class AdbPathTest(unittest.TestCase):
    """2026-11-24: the exe could not find adb (it was only in the Android SDK of another environment); the adb shipped
    inside the exe must come first."""

    def test_bundled_adb_first(self):
        import tempfile
        from unittest import mock

        import checks as B

        with tempfile.TemporaryDirectory() as d:
            adb = Path(d) / "adb" / "adb.exe"
            adb.parent.mkdir()
            adb.write_bytes(b"")
            with mock.patch.object(B.paths, "BUNDLE", Path(d)), mock.patch.object(B.paths, "DATA", Path(d)):
                self.assertEqual(B.adb_path(), adb)

    def test_run_from_a_stable_copy(self):
        """2026-12-07: run from the exe's temp folder (_MEI<random>, new on every start), adb made Windows Firewall
        ask for network access on every translation start. It runs from its copy in the data folder."""
        import tempfile
        from unittest import mock

        import checks as B

        with tempfile.TemporaryDirectory() as d:
            bundle, data = Path(d) / "_MEI123", Path(d) / "data"
            (bundle / "adb").mkdir(parents=True)
            data.mkdir()
            for name, body in (("adb.exe", b"adb 1"), ("AdbWinApi.dll", b"api"), ("AdbWinUsbApi.dll", b"usb")):
                (bundle / "adb" / name).write_bytes(body)
            with mock.patch.object(B.paths, "BUNDLE", bundle), mock.patch.object(B.paths, "DATA", data):
                adb = B.adb_path()
                self.assertEqual(adb, data / "adb" / "adb.exe")
                self.assertEqual(sorted(p.name for p in adb.parent.iterdir()), sorted(B.ADB_FILES))
                self.assertTrue(B.own_adb(adb))
                # The same files again (the next start, another _MEI folder): nothing is copied.
                with mock.patch.object(B.os, "replace", side_effect=AssertionError("copied again")):
                    self.assertEqual(B.adb_path(), adb)
                # A new adb in a new version replaces the copy.
                (bundle / "adb" / "adb.exe").write_bytes(b"adb 2")
                self.assertEqual(B.adb_path().read_bytes(), b"adb 2")
                # The copy is locked (an older adb server runs from it): the bundled one is used.
                (bundle / "adb" / "adb.exe").write_bytes(b"adb 3")
                with mock.patch.object(B.os, "replace", side_effect=PermissionError("in use")):
                    self.assertEqual(B.adb_path(), bundle / "adb" / "adb.exe")
            self.assertEqual(list((data / "adb").glob("*.new")), [])


if __name__ == "__main__":
    unittest.main()
