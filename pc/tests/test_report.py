"""Problem report (report.py): no secret may end up in the zip."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import paths  # noqa: E402
import report  # noqa: E402


class Scrub(unittest.TestCase):
    def test_url_keys_and_tokens(self):
        s = report.scrub("GET https://x.googleapis.com/v1/m?key=AIzaSyA-1234567890abcdefghijklmnopqrstu&alt=json")
        self.assertNotIn("AIzaSy", s)
        self.assertIn("key=***", s)
        self.assertIn("alt=json", s)
        self.assertEqual(report.scrub("ResetDevModeSession.dev?sessionToken=abc123def"),
                         "ResetDevModeSession.dev?sessionToken=***")
        self.assertEqual(report.scrub("Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.e30.x"), "Authorization: Bearer ***")
        self.assertEqual(report.scrub("x-dilmac-signature: 0f3a9c"), "x-dilmac-signature: ***")

    def test_plain_lines_stay(self):
        line = "12:00:01 [TR opus] Kapıyı aç, Jason! (key moment)"
        self.assertEqual(report.scrub(line), line)


class SafeConfig(unittest.TestCase):
    def test_secrets_only_say_whether_set(self):
        cfg = {"gemini_api_key": "AIzaXYZ", "pack_secret": "", "pool_admin_token": "t" * 40, "tv_ip": "192.168.1.59",
               "tv_type": "lg", "region": {"left": 0.1}, "lg_passphrase": "ABC123"}
        safe = report.safe_config(cfg)
        self.assertEqual(safe["gemini_api_key"], "(ayarlı)")
        self.assertEqual(safe["pack_secret"], "(boş)")
        self.assertEqual(safe["pool_admin_token"], "(ayarlı)")
        self.assertEqual(safe["lg_passphrase"], "(ayarlı)")
        self.assertEqual(safe["tv_ip"], "192.168.1.59")
        self.assertEqual(safe["region"], {"left": 0.1})


class MakeReport(unittest.TestCase):
    def test_zip(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "data"
            (data / "updates").mkdir(parents=True)
            (data / "log.txt").write_text("12:00 başladı\nGET /x?token=SECRET1 ok\n", encoding="utf-8")
            (data / "updates" / "setup.log").write_bytes("kurulum bitti".encode("utf-16"))
            (data / "ps5-pairing.json").write_text('{"regist_key": "SECRET2"}', encoding="utf-8")
            out_dir = Path(d) / "desk"
            out_dir.mkdir()
            with mock.patch.object(paths, "DATA", data), \
                    mock.patch.object(paths, "LOG_FILE", data / "log.txt"), \
                    mock.patch.object(paths, "PAIRING_FILE", data / "ps5-pairing.json"), \
                    mock.patch.object(paths, "LG_FILE", data / "lg-tv.json"), \
                    mock.patch.object(paths, "pack_dirs", lambda: []), \
                    mock.patch.object(report, "CRASH_DUMPS", Path(d) / "none"):
                p = report.make_report("2026.12.16.25", {"tv_type": "lg", "gemini_api_key": "SECRET3"},
                                       {"tv": {"level": "bad", "txt": "TV yanıt vermiyor", "data": {}}},
                                       note="LG'de ekran siyah", dest=out_dir)
            self.assertEqual(p.parent, out_dir)
            with zipfile.ZipFile(p) as z:
                names = set(z.namelist())
                everything = "".join(z.read(n).decode("utf-8") for n in names)
                info = z.read("bilgi.txt").decode("utf-8")
                cfg = json.loads(z.read("config.json"))
                setup_log = z.read("setup.log").decode("utf-8")
        self.assertEqual(names, {"bilgi.txt", "config.json", "log.txt", "setup.log"})
        for secret in ("SECRET1", "SECRET2", "SECRET3"):
            self.assertNotIn(secret, everything)
        self.assertIn("Dilmaç 2026.12.16.25", info)
        self.assertIn("tv: [bad] TV yanıt vermiyor", info)
        self.assertIn("PS5 eşlemesi: var", info)
        self.assertIn("LG'de ekran siyah", info)
        self.assertEqual(cfg["tv_type"], "lg")
        self.assertEqual(setup_log, "kurulum bitti")

    def test_long_log_keeps_its_end(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "log.txt"
            f.write_bytes("".join(f"satır {i}\n" for i in range(1000)).encode("utf-8"))
            text = report._tail(f, limit=100)
        self.assertTrue(text.startswith("[… baştan kısaltıldı]\n"))
        self.assertTrue(text.endswith("satır 999\n"))
        self.assertNotIn("satır 0\n", text)


if __name__ == "__main__":
    unittest.main()
