"""build_exe's version info: code signing checks the product name and version of every signed file."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import build_exe  # noqa: E402


class VersionInfo(unittest.TestCase):
    def test_four_numbers(self):
        self.assertEqual(build_exe.version_numbers("2026.12.16.25"), (2026, 12, 16, 25))
        self.assertEqual(build_exe.version_numbers("2026.01.05"), (2026, 1, 5, 0))  # a local build: three numbers
        self.assertEqual(build_exe.version_numbers("2026.12.16.70000"), (2026, 12, 16, 65535))

    def test_pyinstaller_reads_it(self):
        try:
            from PyInstaller.utils.win32.versioninfo import load_version_info_from_text_file
        except ImportError:
            self.skipTest("PyInstaller yok")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "version-info.txt"
            f.write_text(build_exe.version_info_text("2026.12.16.25"), encoding="utf-8")
            info = load_version_info_from_text_file(str(f))
        strings = {s.name: s.val for s in info.kids[0].kids[0].kids}
        self.assertEqual(strings["ProductName"], "Dilmaç")
        self.assertEqual(strings["ProductVersion"], "2026.12.16.25")
        self.assertEqual(strings["OriginalFilename"], "Dilmac.exe")
        self.assertEqual((info.ffi.fileVersionMS >> 16, info.ffi.fileVersionMS & 0xFFFF,
                          info.ffi.fileVersionLS >> 16, info.ffi.fileVersionLS & 0xFFFF), (2026, 12, 16, 25))


if __name__ == "__main__":
    unittest.main()
